"""`graphics` (2D games) and `ui` (styled desktop apps) modules, built on Tk, which ships with Python and FLINT."""
import math
import os
import sys
import time

from ..errors import FlintError
from ..runtime import accepts_args, call_flint, exporter, fmt, native_method

try:
    import tkinter as tk
    import tkinter.font as tkfont
except ImportError:                                           # a Python without Tk: GUI modules explain it
    tk = tkfont = None

GRAPHICS, UI = {}, {}
g_ = exporter(GRAPHICS, "graphics")
u_ = exporter(UI, "ui")

THEMES = {
    "dark": dict(bg="#101114", surface="#17191E", raised="#1E2128", border="#262A31", fg="#F1F3F5", dim="#9298A2",
                 accent="#6B8AB8", accent_hi="#86A2CB", accent_fg="#0B0C0E", danger="#E5848E"),
    "light": dict(bg="#F5F6F8", surface="#FFFFFF", raised="#EDEFF2", border="#D5D9E0", fg="#16181D", dim="#5C6370",
                  accent="#3D6FB6", accent_hi="#5686C9", accent_fg="#FFFFFF", danger="#C0392B"),
}


# ----------------------------------------------------------------------------- shared Tk host
class Host:
    root, wins = None, []

    @classmethod
    def get(cls):
        if tk is None:
            raise FlintError("This build of Python has no tkinter, so windows are unavailable",
                             None, "Install FLINT with the installer, or reinstall Python with 'tcl/tk and IDLE' enabled.")
        if cls.root is None:
            try:
                cls.root = tk.Tk()
            except tk.TclError as e:
                raise FlintError(f"Cannot open a window: {e}", None, "Graphical programs need a desktop session.")
            cls.root.withdraw()
            ms = os.environ.get("FLINT_AUTOCLOSE_MS")           # lets tests and CI close windows automatically
            if ms: cls.root.after(int(ms), cls.close_all)
        return cls.root

    @classmethod
    def close_all(cls):
        for w in list(cls.wins): w.close()
        if cls.root: cls.root.quit()

    @classmethod
    def reset(cls):
        if cls.root is not None:
            try: cls.root.destroy()
            except tk.TclError: pass
        cls.root, cls.wins = None, []

    @classmethod
    def closed(cls, w):
        if w in cls.wins: cls.wins.remove(w)
        if not cls.wins and cls.root: cls.root.quit()


def cb(fn, *args):
    """Run a FLINT callback from a Tk event. Errors are reported, not fatal, so one bug never freezes a window."""
    if fn is None: return None
    try:
        return call_flint(fn, *args[:accepts_args(fn)])
    except FlintError as e:
        sys.stderr.write(f"error in callback: {e.msg}" + (f" (line {e.line})" if e.line else "") + "\n"); sys.stderr.flush()


def center(top, w, h):
    top.update_idletasks()
    top.geometry(f"{w}x{h}+{max(0, (top.winfo_screenwidth() - w) // 2)}+{max(0, (top.winfo_screenheight() - h) // 3)}")


def dark_titlebar(top, theme_name, colors):
    """Windows 10/11: ask DWM for a dark (or light) native title bar; on Windows 11 also tint it to the theme."""
    if sys.platform != "win32": return
    try:
        import ctypes
        top.update_idletasks()
        u, d = ctypes.windll.user32, ctypes.windll.dwmapi
        u.GetParent.restype = ctypes.c_void_p; u.GetParent.argtypes = [ctypes.c_void_p]
        hwnd = u.GetParent(top.winfo_id())
        dark = ctypes.c_int(1 if theme_name == "dark" else 0)
        d.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        d.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), 4)                   # DWMWA_USE_IMMERSIVE_DARK_MODE
        hexcol = lambda h: int(h[5:7], 16) << 16 | int(h[3:5], 16) << 8 | int(h[1:3], 16)
        for attr, key in ((35, "bg"), (36, "fg"), (34, "border")):                # caption, text, border (Windows 11)
            c = ctypes.c_uint(hexcol(colors[key]))
            d.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(c), 4)
    except Exception:
        pass


# ----------------------------------------------------------------------------- drawing (shared by games and ui canvases)
class Drawing:
    canvas = None

    def _need(self):
        if not self.is_open(): raise FlintError("This window has been closed")

    def _item(self, fn, *a, **kw):
        self._need()
        try:
            return fn(*a, **kw)
        except tk.TclError as e:
            raise FlintError(f"Drawing failed: {e}", None, 'Colors are names like "red" or hex like "#6B8AB8".')

    def _font(self, size, bold):
        return (self.family(), int(size), "bold" if bold else "normal")

    def family(self):
        return "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

    def d_clear(self, color=None):
        self._need(); self.canvas.delete("all")
        if color: self._item(self.canvas.configure, bg=color)

    def d_rect(self, x, y, w, h, color="white", outline=None, line_width=1):
        self._item(self.canvas.create_rectangle, x, y, x + w, y + h, fill=color or "", outline=outline or "", width=line_width)

    def d_circle(self, x, y, r, color="white", outline=None, line_width=1):
        self._item(self.canvas.create_oval, x - r, y - r, x + r, y + r, fill=color or "", outline=outline or "", width=line_width)

    def d_line(self, x1, y1, x2, y2, color="white", width=1):
        self._item(self.canvas.create_line, x1, y1, x2, y2, fill=color, width=width, capstyle="round")

    def d_polygon(self, points, color="white", outline=None):
        flat = [float(c) for p in points for c in (p if isinstance(p, (list, tuple)) else [p])]
        if len(flat) < 6 or len(flat) % 2: raise FlintError("polygon() needs at least 3 points, like [[0, 0], [50, 0], [25, 40]]")
        self._item(self.canvas.create_polygon, *flat, fill=color or "", outline=outline or "")

    def d_text(self, x, y, text, color="white", size=14, anchor="nw", bold=False):
        self._item(self.canvas.create_text, x, y, text=fmt(text), fill=color, font=self._font(size, bold), anchor=anchor)

    def d_image(self, x, y, path, anchor="nw"):
        self._need()
        cache = self.__dict__.setdefault("_imgs", {})
        if path not in cache:
            try: cache[path] = tk.PhotoImage(file=path)
            except tk.TclError as e: raise FlintError(f"Cannot load image '{path}': {e}", None, "Tk reads PNG and GIF files.")
        self._item(self.canvas.create_image, x, y, image=cache[path], anchor=anchor)

    DRAW = {"clear": d_clear, "rect": d_rect, "circle": d_circle, "line": d_line, "polygon": d_polygon, "text": d_text, "image": d_image}


DRAW_MEMBERS = {"clear": "clear(color = null)", "rect": "rect(x, y, width, height, color = \"white\", outline = null, line_width = 1)",
                "circle": "circle(x, y, radius, color = \"white\", outline = null, line_width = 1)",
                "line": "line(x1, y1, x2, y2, color = \"white\", width = 1)", "polygon": "polygon(points, color = \"white\", outline = null)",
                "text": "text(x, y, text, color = \"white\", size = 14, anchor = \"nw\", bold = false)", "image": "image(x, y, path, anchor = \"nw\")"}


# ----------------------------------------------------------------------------- graphics: games
GAME_MEMBERS = {**DRAW_MEMBERS, "is_open": "is_open()", "present": "present(fps = 60)", "close": "close()",
                "key_down": "key_down(name)", "key_pressed": "key_pressed(name)", "mouse_x": "mouse_x()", "mouse_y": "mouse_y()",
                "mouse_down": "mouse_down(button = 1)", "mouse_pressed": "mouse_pressed(button = 1)", "set_title": "set_title(title)"}
ALIASES = {"enter": "return", "esc": "escape", "space": "space", " ": "space"}


class GameWindow(Drawing):
    def __init__(self, title, width, height, background, resizable):
        root = Host.get()
        self.top = tk.Toplevel(root)
        self.top.title(title); self.top.resizable(resizable, resizable)
        self.width, self.height, self.title, self.open = width, height, title, True
        try:
            self.canvas = tk.Canvas(self.top, width=width, height=height, bg=background, highlightthickness=0)
        except tk.TclError:
            self.top.destroy(); raise FlintError(f"Unknown background color '{background}'")
        self.canvas.pack(fill="both", expand=True)
        self.down, self.pressed, self.mdown, self.mpressed, self.mx, self.my = set(), set(), set(), set(), 0, 0
        t = self.top
        t.bind("<KeyPress>", lambda e: self._key(e, True)); t.bind("<KeyRelease>", lambda e: self._key(e, False))
        self.canvas.bind("<Motion>", self._motion); self.canvas.bind("<B1-Motion>", self._motion)
        for b in (1, 2, 3):
            self.canvas.bind(f"<ButtonPress-{b}>", lambda e, b=b: (self._motion(e), self.mdown.add(b), self.mpressed.add(b)))
            self.canvas.bind(f"<ButtonRelease-{b}>", lambda e, b=b: self.mdown.discard(b))
        t.protocol("WM_DELETE_WINDOW", self.close)
        center(t, width, height)
        t.focus_force(); t.update()
        self.last = time.perf_counter()
        Host.wins.append(self)

    def is_open(self): return self.open

    def _key(self, e, down):
        k = e.keysym.lower()
        if down:
            if k not in self.down: self.pressed.add(k)
            self.down.add(k)
        else:
            self.down.discard(k)

    def _motion(self, e): self.mx, self.my = e.x, e.y

    def close(self):
        if self.open:
            self.open = False
            try: self.top.destroy()
            except tk.TclError: pass
            Host.closed(self)

    def present(self, fps=60):
        """Show what you drew, wait for the next frame, and return the seconds since the last frame."""
        if not self.open: return 0.0
        self.pressed.clear(); self.mpressed.clear()
        try: self.top.update()
        except tk.TclError:
            self.close(); return 0.0
        if fps and fps > 0:
            wait = 1.0 / fps - (time.perf_counter() - self.last)
            if wait > 0: time.sleep(wait)
        now = time.perf_counter()
        dt, self.last = now - self.last, now
        return dt

    def flint_type(self): return "game"
    def flint_str(self): return f"<game window {self.title!r} {self.width}x{self.height}>"

    def flint_get(self, name, line=None):
        if name in ("width", "height", "title"): return getattr(self, name)
        if name in Drawing.DRAW: return native_method(lambda *a, _f=Drawing.DRAW[name], **kw: _f(self, *a, **kw), "game." + name)
        simple = {"is_open": self.is_open, "close": self.close, "present": self.present,
                  "key_down": lambda n: ALIASES.get(str(n).lower(), str(n).lower()) in self.down,
                  "key_pressed": lambda n: ALIASES.get(str(n).lower(), str(n).lower()) in self.pressed,
                  "mouse_x": lambda: self.mx, "mouse_y": lambda: self.my,
                  "mouse_down": lambda b=1: b in self.mdown, "mouse_pressed": lambda b=1: b in self.mpressed,
                  "set_title": lambda t: (setattr(self, "title", t), self.top.title(t))[0]}
        if name in simple: return native_method(simple[name], "game." + name)
        raise FlintError(f"game window has no member '{name}'", line)


@g_
def window(title="FLINT Game", width=640, height=480, background="#101114", resizable=False):
    for label, v in (("width", width), ("height", height)):
        if isinstance(v, bool) or not isinstance(v, int) or not 50 <= v <= 8000: raise FlintError(f"graphics.window(): {label} must be a whole number from 50 to 8000")
    return GameWindow(str(title), width, height, background, bool(resizable))


@g_
def rgb(red, green, blue):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in (red, green, blue))


@g_
def overlap(x1, y1, w1, h1, x2, y2, w2, h2):
    return x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1


@g_
def distance(x1, y1, x2, y2):
    return math.hypot(x2 - x1, y2 - y1)


@g_
def clamp(value, low, high):
    return max(low, min(high, value))


# ----------------------------------------------------------------------------- ui: desktop apps
class Btn(tk.Canvas if tk else object):
    """Rounded, hover-aware button drawn on a canvas so it matches the theme exactly."""

    def __init__(self, master, text, command, th, font, style="primary", pad=(18, 9), bg=None):
        self.th, self.fn, self.style, self.label, self.fnt, self.enabled, self.hot = th, command, style, text, font, True, False
        w, h = font.measure(text) + 2 * pad[0], font.metrics("linespace") + 2 * pad[1]
        super().__init__(master, width=w, height=h, bg=bg or th["bg"], highlightthickness=0, cursor="hand2")
        self.bind("<Enter>", lambda e: self._hot(True)); self.bind("<Leave>", lambda e: self._hot(False))
        self.bind("<ButtonRelease-1>", self._click); self.bind("<Configure>", lambda e: self.paint())
        self.paint()

    def _hot(self, v): self.hot = v; self.paint()

    def _click(self, e):
        if self.enabled and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height(): cb(self.fn)

    def paint(self):
        self.delete("all")
        w, h, th = self.winfo_width() or int(self["width"]), self.winfo_height() or int(self["height"]), self.th
        base, hi, fg = {"primary": (th["accent"], th["accent_hi"], th["accent_fg"]), "danger": (th["danger"], th["danger"], th["accent_fg"]),
                        "secondary": (th["raised"], th["border"], th["fg"])}[self.style]
        if not self.enabled: base, hi, fg = th["raised"], th["raised"], th["dim"]
        r = 8
        pts = [r, 0, w - r, 0, w, 0, w, r, w, h - r, w, h, w - r, h, r, h, 0, h, 0, h - r, 0, r, 0, 0]
        self.create_polygon(pts, smooth=True, fill=hi if self.hot and self.enabled else base, outline="")
        self.create_text(w / 2, h / 2, text=self.label, fill=fg, font=self.fnt)


class Check(tk.Canvas if tk else object):
    def __init__(self, master, text, th, font, checked, bg):
        self.th, self.checked, self.fn = th, bool(checked), None
        w = font.measure(text) + 34
        super().__init__(master, width=w, height=font.metrics("linespace") + 10, bg=bg, highlightthickness=0, cursor="hand2")
        self.text, self.fnt = text, font
        self.bind("<Button-1>", lambda e: self.toggle()); self.paint()

    def toggle(self, value=None):
        self.checked = (not self.checked) if value is None else bool(value)
        self.paint(); cb(self.fn, self.checked)

    def paint(self):
        self.delete("all")
        h = int(self["height"]); th = self.th
        self.create_rectangle(2, h / 2 - 9, 20, h / 2 + 9, fill=th["accent"] if self.checked else th["raised"], outline=th["accent"] if self.checked else th["border"], width=2)
        if self.checked: self.create_line(6, h / 2, 10, h / 2 + 4, 16, h / 2 - 5, fill=th["accent_fg"], width=2)
        self.create_text(30, h / 2, text=self.text, fill=th["fg"], font=self.fnt, anchor="w")


class Bar(tk.Canvas if tk else object):
    def __init__(self, master, th, bg, height=10):
        super().__init__(master, height=height, bg=bg, highlightthickness=0)
        self.th, self.value = th, 0.0
        self.bind("<Configure>", lambda e: self.paint())

    def paint(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self["height"])
        self.create_line(h / 2, h / 2, w - h / 2, h / 2, width=h, capstyle="round", fill=self.th["raised"])
        if self.value > 0: self.create_line(h / 2, h / 2, max(h / 2, h / 2 + (w - h) * self.value), h / 2, width=h, capstyle="round", fill=self.th["accent"])


class Widget:
    """What FLINT sees for every control: properties via flint_get/flint_set, actions as methods."""

    def __init__(self, kind, tkw, props=None, setters=None, methods=None):
        self.kind, self.tkw, self.props, self.setters, self.methods = kind, tkw, props or {}, setters or {}, methods or {}

    def flint_type(self): return self.kind
    def flint_str(self): return f"<{self.kind}>"

    def flint_get(self, name, line=None):
        if name in self.props: return self.props[name]()
        if name in self.methods: return native_method(self.methods[name], f"{self.kind}.{name}")
        raise FlintError(f"{self.kind} has no member '{name}'", line)

    def flint_set(self, name, value, line=None):
        if name not in self.setters: raise FlintError(f"{self.kind} has no settable property '{name}'", line)
        self.setters[name](value)


class Container:
    """Layout + widget factory, shared by windows, rows and columns."""

    def __init__(self, win, frame, orient):
        self.win, self.frame, self.orient, self.th = win, frame, orient, win.th

    def _bg(self): return self.frame.cget("bg")

    def _font(self, size=None, bold=False):
        return tkfont.Font(family=self.win.font, size=int(size or self.win.base_size), weight="bold" if bold else "normal")

    def _place(self, w, expand=False, align=None, padding=None):
        gap = self.win.gap if padding is None else padding
        if self.orient == "column":
            w.pack(side="top", fill="both" if expand else ("x" if align is None else "none"), expand=expand,
                   anchor={"left": "w", "right": "e", "center": "center"}.get(align, "w") if align else "w", pady=(0, gap))
        else:
            w.pack(side="left", fill="both" if expand else "y", expand=expand, padx=(0, gap))
        return w

    def _bgfor(self, background): return background or self._bg()

    # ----- widgets
    def m_label(self, text="", color=None, size=None, bold=False, align="left", background=None, expand=False, padding=None):
        lab = tk.Label(self.frame, text=fmt(text), bg=self._bgfor(background), fg=color or self.th["fg"], font=self._font(size, bold),
                       anchor={"left": "w", "right": "e", "center": "center"}.get(align, "w"), justify={"left": "left", "right": "right", "center": "center"}.get(align, "left"))
        self._place(lab, expand, "left" if align == "left" else None, padding)
        lab.configure(wraplength=0)
        return Widget("label", lab, {"text": lambda: lab.cget("text")},
                      {"text": lambda v: lab.config(text=fmt(v)), "color": lambda v: lab.config(fg=v), "background": lambda v: lab.config(bg=v)})

    def m_button(self, text, on_click=None, style="primary", align=None, size=None, expand=False, padding=None):
        if style not in ("primary", "secondary", "danger"): raise FlintError("button style must be \"primary\", \"secondary\" or \"danger\"")
        b = Btn(self.frame, fmt(text), on_click, self.th, self._font(size, True), style, bg=self._bg())
        self._place(b, expand, align or "left", padding)
        def set_enabled(v): b.enabled = bool(v); b.paint()
        def set_text(v): b.label = fmt(v); b.paint()
        return Widget("button", b, {"text": lambda: b.label, "enabled": lambda: b.enabled},
                      {"text": set_text, "enabled": set_enabled, "on_click": lambda f: setattr(b, "fn", f)})

    def m_input(self, placeholder="", text="", on_change=None, on_enter=None, password=False, width=None, expand=False, padding=None):
        th, ph = self.th, str(placeholder)
        e = tk.Entry(self.frame, bg=th["surface"], fg=th["fg"], insertbackground=th["fg"], relief="flat", font=self._font(), highlightthickness=1,
                     highlightbackground=th["border"], highlightcolor=th["accent"], disabledbackground=th["raised"], **({"width": int(width)} if width else {}))
        state = {"ph": False, "chg": on_change, "ent": on_enter}
        def show_ph():
            if not e.get() and ph and e.focus_get() is not e:
                state["ph"] = True; e.config(fg=th["dim"], show=""); e.delete(0, "end"); e.insert(0, ph)
        def hide_ph(_e=None):
            if state["ph"]:
                state["ph"] = False; e.delete(0, "end"); e.config(fg=th["fg"], show="•" if password else "")
        def get(): return "" if state["ph"] else e.get()
        def set_(v):
            hide_ph(); e.delete(0, "end"); e.insert(0, fmt(v)); show_ph()
        e.bind("<FocusIn>", hide_ph); e.bind("<FocusOut>", lambda ev: show_ph())
        e.bind("<KeyRelease>", lambda ev: None if state["ph"] else cb(state["chg"], get()))
        e.bind("<Return>", lambda ev: cb(state["ent"], get()))
        if password: e.config(show="•")
        if text: e.insert(0, fmt(text))
        self._place(e, expand if expand else False, None, padding); e.pack_configure(fill="x" if self.orient == "column" else "none", ipady=6)
        show_ph()
        return Widget("input", e, {"text": get}, {"text": set_, "on_change": lambda f: state.__setitem__("chg", f), "on_enter": lambda f: state.__setitem__("ent", f)},
                      {"get": get, "set": set_, "clear": lambda: set_(""), "focus": e.focus_set})

    def m_text(self, text="", rows=6, expand=False, padding=None, readonly=False):
        th = self.th
        box = tk.Frame(self.frame, bg=th["border"], padx=1, pady=1)
        t = tk.Text(box, bg=th["surface"], fg=th["fg"], insertbackground=th["fg"], relief="flat", font=self._font(), height=int(rows), wrap="word", borderwidth=0,
                    highlightthickness=0, padx=8, pady=6, selectbackground=th["accent"], selectforeground=th["accent_fg"])
        t.pack(fill="both", expand=True); t.insert("1.0", fmt(text))
        if readonly: t.config(state="disabled")
        self._place(box, expand, None, padding); box.pack_configure(fill="both" if expand else "x")
        def set_(v):
            t.config(state="normal"); t.delete("1.0", "end"); t.insert("1.0", fmt(v)); t.config(state="disabled" if readonly else "normal")
        def append(v):
            t.config(state="normal"); t.insert("end", fmt(v)); t.see("end"); t.config(state="disabled" if readonly else "normal")
        get = lambda: t.get("1.0", "end-1c")
        return Widget("text", t, {"text": get}, {"text": set_}, {"get": get, "set": set_, "append": append, "clear": lambda: set_("")})

    def m_checkbox(self, text, checked=False, on_change=None, padding=None):
        c = Check(self.frame, fmt(text), self.th, self._font(), checked, self._bg()); c.fn = on_change
        self._place(c, False, "left", padding)
        return Widget("checkbox", c, {"checked": lambda: c.checked, "text": lambda: c.text},
                      {"checked": lambda v: c.toggle(bool(v)), "on_change": lambda f: setattr(c, "fn", f)})

    def m_slider(self, low=0, high=100, value=None, on_change=None, expand=False, padding=None):
        th, st = self.th, {"fn": on_change}
        s = tk.Scale(self.frame, from_=low, to=high, orient="horizontal", showvalue=False, bg=th["accent"], fg=th["fg"], troughcolor=th["raised"],
                     activebackground=th["accent_hi"], highlightthickness=0, borderwidth=0, sliderrelief="flat", sliderlength=18, width=14,
                     command=lambda v: cb(st["fn"], float(v) if ("." in str(v)) else int(v)))
        s.set(low if value is None else value)
        self._place(s, expand, None, padding); s.pack_configure(fill="x" if self.orient == "column" else "none")
        return Widget("slider", s, {"value": s.get}, {"value": s.set, "on_change": lambda f: st.__setitem__("fn", f)})

    def m_list(self, items=None, rows=8, on_select=None, expand=False, padding=None):
        th, st = self.th, {"fn": on_select}
        box = tk.Frame(self.frame, bg=th["border"], padx=1, pady=1)
        lb = tk.Listbox(box, bg=th["surface"], fg=th["fg"], selectbackground=th["accent"], selectforeground=th["accent_fg"], relief="flat", borderwidth=0,
                        highlightthickness=0, font=self._font(), height=int(rows), activestyle="none", exportselection=False)
        lb.pack(fill="both", expand=True)
        for i in items or []: lb.insert("end", fmt(i))
        lb.bind("<<ListboxSelect>>", lambda e: cb(st["fn"], (lb.curselection() or [-1])[0]))
        self._place(box, expand, None, padding); box.pack_configure(fill="both" if expand else "x")
        sel = lambda: (lb.curselection() or [-1])[0]
        def remove(i):
            if not 0 <= i < lb.size(): raise FlintError(f"list has no item {i}")
            lb.delete(i)
        return Widget("list", lb, {"selected": sel, "count": lb.size, "selected_item": lambda: lb.get(sel()) if sel() >= 0 else None},
                      {"on_select": lambda f: st.__setitem__("fn", f)},
                      {"add": lambda v: lb.insert("end", fmt(v)), "remove": remove, "clear": lambda: lb.delete(0, "end"),
                       "items": lambda: list(lb.get(0, "end")), "select": lambda i: (lb.selection_clear(0, "end"), lb.selection_set(i))[0]})

    def m_progress(self, value=0.0, expand=False, padding=None):
        b = Bar(self.frame, self.th, self._bg()); b.value = float(value)
        self._place(b, expand, None, padding); b.pack_configure(fill="x" if self.orient == "column" else "none")
        def set_(v): b.value = max(0.0, min(1.0, float(v))); b.paint()
        return Widget("progress", b, {"value": lambda: b.value}, {"value": set_})

    def m_image(self, path, padding=None):
        try: img = tk.PhotoImage(file=path)
        except tk.TclError as e: raise FlintError(f"Cannot load image '{path}': {e}", None, "Tk reads PNG and GIF files.")
        lab = tk.Label(self.frame, image=img, bg=self._bg()); lab.image = img
        self._place(lab, False, "left", padding)
        def set_(p):
            try: im = tk.PhotoImage(file=p)
            except tk.TclError as e: raise FlintError(f"Cannot load image '{p}': {e}")
            lab.config(image=im); lab.image = im
        return Widget("image", lab, {}, {}, {"set": set_})

    def m_canvas(self, width=300, height=200, on_click=None, background=None, padding=None):
        c = CanvasWidget(self, width, height, background or self.th["surface"], on_click)
        return c

    def m_spacer(self, size=None):
        f = tk.Frame(self.frame, bg=self._bg(), **({"height": int(size)} if size and self.orient == "column" else {"width": int(size)} if size else {}))
        if size: self._place(f, False, None, 0)
        else: f.pack(fill="both", expand=True)

    def m_divider(self):
        f = tk.Frame(self.frame, bg=self.th["border"], height=1 if self.orient == "column" else 20, width=1 if self.orient == "row" else 1)
        self._place(f, False, None, self.win.gap)
        if self.orient == "column": f.pack_configure(fill="x")

    def m_row(self, background=None, padding=0, expand=False, align=None):
        return self._sub("row", background, padding, expand)

    def m_column(self, background=None, padding=0, expand=False, align=None):
        return self._sub("column", background, padding, expand)

    def m_card(self, padding=14, expand=False):
        """A raised panel: a column with a slightly lighter background and inner padding."""
        return self._sub("column", self.th["surface"], padding, expand, border=True)

    def _sub(self, orient, background, padding, expand, border=False):
        outer = tk.Frame(self.frame, bg=self.th["border"] if border else self._bg(), **({"padx": 1, "pady": 1} if border else {}))
        f = tk.Frame(outer, bg=background or self._bg(), padx=int(padding), pady=int(padding))
        f.pack(fill="both", expand=True)
        self._place(outer, expand, None, None); (outer.pack_configure(fill="both" if expand else ("x" if self.orient == "column" else "y")))
        return SubContainer(self.win, f, orient)


class SubContainer(Container):
    def flint_type(self): return "container"
    def flint_str(self): return "<container>"

    def flint_get(self, name, line=None):
        if name in CONTAINER_MEMBERS: return native_method(getattr(self, "m_" + name), "ui." + name)
        raise FlintError(f"container has no member '{name}'", line)


class CanvasWidget(Drawing):
    def __init__(self, parent, width, height, bg, on_click):
        self.parent, self.fn, self.mx, self.my = parent, on_click, 0, 0
        self.canvas = tk.Canvas(parent.frame, width=width, height=height, bg=bg, highlightthickness=1, highlightbackground=parent.th["border"])
        parent._place(self.canvas, False, "left", None)
        self.canvas.bind("<Motion>", lambda e: (setattr(self, "mx", e.x), setattr(self, "my", e.y)))
        self.canvas.bind("<Button-1>", lambda e: cb(self.fn, e.x, e.y))

    def is_open(self): return self.canvas.winfo_exists()
    def flint_type(self): return "canvas"
    def flint_str(self): return "<canvas>"

    def flint_get(self, name, line=None):
        if name in Drawing.DRAW: return native_method(lambda *a, _f=Drawing.DRAW[name], **kw: _f(self, *a, **kw), "canvas." + name)
        if name in ("mouse_x", "mouse_y"): return native_method(lambda: self.mx if name == "mouse_x" else self.my, "canvas." + name)
        raise FlintError(f"canvas has no member '{name}'", line)

    def flint_set(self, name, value, line=None):
        if name == "on_click": self.fn = value
        else: raise FlintError(f"canvas has no settable property '{name}'", line)


CONTAINER_MEMBERS = {"label": "label(text, color = null, size = null, bold = false, align = \"left\")", "button": "button(text, on_click = null, style = \"primary\")",
                     "input": "input(placeholder = \"\", text = \"\", on_change = null, on_enter = null, password = false)",
                     "text": "text(text = \"\", rows = 6, readonly = false)", "checkbox": "checkbox(text, checked = false, on_change = null)",
                     "slider": "slider(low = 0, high = 100, value = null, on_change = null)", "list": "list(items = [], rows = 8, on_select = null)",
                     "progress": "progress(value = 0.0)", "image": "image(path)", "canvas": "canvas(width = 300, height = 200, on_click = null)",
                     "spacer": "spacer(size = null)", "divider": "divider()", "row": "row(background = null, padding = 0)",
                     "column": "column(background = null, padding = 0)", "card": "card(padding = 14)"}
WINDOW_EXTRA = {"run": "run()", "close": "close()", "set_title": "set_title(title)", "every": "every(milliseconds, function)",
                "after": "after(milliseconds, function)", "cancel": "cancel(timer)", "on_key": "on_key(function)"}
UI_MEMBERS = {**CONTAINER_MEMBERS, **WINDOW_EXTRA}


class UIWindow(Container):
    def __init__(self, title, width, height, theme, accent, background, font, frameless, resizable):
        if theme not in THEMES: raise FlintError(f"ui.window(): theme must be \"dark\" or \"light\", not {theme!r}")
        th = dict(THEMES[theme])
        if accent:
            th["accent"] = th["accent_hi"] = accent
        if background: th["bg"] = background
        self.th, self.theme_name, self.title, self.open = th, theme, title, True
        self.font = font or ("Segoe UI" if sys.platform == "win32" else "DejaVu Sans")
        self.base_size, self.gap = 11, 10
        root = Host.get()
        self.top = tk.Toplevel(root)
        self.top.title(title); self.top.configure(bg=th["bg"]); self.top.resizable(bool(resizable), bool(resizable))
        self.frameless, self.timers, self.keyfn = frameless, set(), None
        shell = self.top
        if frameless: shell = self._chrome(width)
        body = tk.Frame(shell, bg=th["bg"], padx=20, pady=18)
        body.pack(fill="both", expand=True)
        super().__init__(self, body, "column")
        self.win = self
        self.top.protocol("WM_DELETE_WINDOW", self.close)
        self.top.bind("<Key>", lambda e: cb(self.keyfn, e.keysym.lower()))
        self.size = (width, height)
        center(self.top, width, height)
        if not frameless: dark_titlebar(self.top, theme, th)
        Host.wins.append(self)

    # ----- frameless: our own dark title bar with drag + minimize + close
    def _chrome(self, width):
        th, t = self.th, self.top
        t.overrideredirect(True)
        outer = tk.Frame(t, bg=th["border"], padx=1, pady=1); outer.pack(fill="both", expand=True)
        inner = tk.Frame(outer, bg=th["bg"]); inner.pack(fill="both", expand=True)
        bar = tk.Frame(inner, bg=th["surface"], height=34); bar.pack(fill="x"); bar.pack_propagate(False)
        self.title_lbl = tk.Label(bar, text=self.title, bg=th["surface"], fg=th["dim"], font=(self.font, 9)); self.title_lbl.pack(side="left", padx=14)
        for text, cmd, hover in (("✕", self.close, th["danger"]), ("—", self._minimize, th["raised"])):
            b = tk.Label(bar, text=text, bg=th["surface"], fg=th["dim"], font=(self.font, 10), width=5, cursor="hand2")
            b.pack(side="right", fill="y"); b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, b=b, h=hover: b.config(bg=h, fg=th["fg"])); b.bind("<Leave>", lambda e, b=b: b.config(bg=th["surface"], fg=th["dim"]))
        def start(e): self._d = (e.x_root - t.winfo_x(), e.y_root - t.winfo_y())
        def move(e): t.geometry(f"+{e.x_root - self._d[0]}+{e.y_root - self._d[1]}")
        for w in (bar, self.title_lbl): w.bind("<ButtonPress-1>", start); w.bind("<B1-Motion>", move)
        t.after(100, self._taskbar)
        return inner

    def _minimize(self):
        self.top.overrideredirect(False); self.top.iconify()
        self.top.bind("<Map>", self._restore_chrome)

    def _restore_chrome(self, e):
        if e.widget is self.top:
            self.top.unbind("<Map>"); self.top.after(30, lambda: (self.top.overrideredirect(True), self._taskbar()))

    def _taskbar(self):
        if sys.platform != "win32": return
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p; u.GetParent.argtypes = [ctypes.c_void_p]
            u.GetWindowLongW.restype = ctypes.c_long; u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
            h = u.GetParent(self.top.winfo_id())
            u.SetWindowLongW(h, -20, (u.GetWindowLongW(h, -20) & ~0x80) | 0x40000)
            self.top.withdraw(); self.top.after(30, self.top.deiconify)
        except Exception:
            pass

    # ----- window API
    def close(self):
        if self.open:
            self.open = False
            for t in list(self.timers):
                try: self.top.after_cancel(t)
                except tk.TclError: pass
            try: self.top.destroy()
            except tk.TclError: pass
            Host.closed(self)

    def m_run(self):
        Host.get().mainloop()

    def m_close(self): self.close()

    def m_set_title(self, title):
        self.title = str(title); self.top.title(self.title)
        if self.frameless: self.title_lbl.config(text=self.title)

    def m_after(self, ms, fn):
        def fire():
            self.timers.discard(tid); cb(fn)
        tid = self.top.after(int(ms), fire); self.timers.add(tid)
        return tid

    def m_every(self, ms, fn):
        box = {}
        def tick():
            cb(fn)
            if self.open and box.get("on", True):
                box["id"] = self.top.after(int(ms), tick); self.timers.add(box["id"])
        box["id"] = self.top.after(int(ms), tick); self.timers.add(box["id"])
        return box["id"]

    def m_cancel(self, timer):
        try: self.top.after_cancel(timer); self.timers.discard(timer)
        except tk.TclError: pass

    def m_on_key(self, fn): self.keyfn = fn

    def flint_type(self): return "window"
    def flint_str(self): return f"<ui window {self.title!r}>"

    def flint_get(self, name, line=None):
        if name in UI_MEMBERS: return native_method(getattr(self, "m_" + name), "ui." + name)
        if name == "title": return self.title
        if name in ("width", "height"): return self.size[0 if name == "width" else 1]
        if name == "is_open": return native_method(lambda: self.open, "ui.is_open")
        raise FlintError(f"ui window has no member '{name}'", line)

    def flint_set(self, name, value, line=None):
        if name == "title": self.m_set_title(value)
        else: raise FlintError(f"ui window has no settable property '{name}'", line)


@u_
def window(title="FLINT App", width=480, height=360, theme="dark", accent=None, background=None, font=None, frameless=False, resizable=True):
    for label, v in (("width", width), ("height", height)):
        if isinstance(v, bool) or not isinstance(v, int) or not 120 <= v <= 8000: raise FlintError(f"ui.window(): {label} must be a whole number from 120 to 8000")
    return UIWindow(str(title), width, height, theme, accent, background, font, bool(frameless), resizable)


def _dialog(kind, *a, **kw):
    from tkinter import filedialog, messagebox, simpledialog
    root = Host.get()
    return {"info": messagebox.showinfo, "ask": messagebox.askyesno, "text": simpledialog.askstring, "open": filedialog.askopenfilename,
            "save": filedialog.asksaveasfilename, "dir": filedialog.askdirectory}[kind](*a, **kw)


@u_
def message(text, title="FLINT"):
    _dialog("info", title, fmt(text))


@u_
def confirm(text, title="FLINT"):
    return bool(_dialog("ask", title, fmt(text)))


@u_
def ask(prompt, default="", title="FLINT"):
    return _dialog("text", title, fmt(prompt), initialvalue=default)


@u_
def open_file(title="Open file"):
    return _dialog("open", title=title) or None


@u_
def save_file(title="Save file"):
    return _dialog("save", title=title) or None


@u_
def choose_folder(title="Choose a folder"):
    return _dialog("dir", title=title) or None
