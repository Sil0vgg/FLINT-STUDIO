"""FLINT Studio: a modern desktop IDE for FLINT (Tkinter, no third-party dependencies)."""
import codecs
import os
import pathlib
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, ttk

from . import intel, settings, splash, templates, ui_widgets as W
from .editor import EXT, SAMPLE, Editor
from .ui_widgets import (ACC, BG, BORDER, DIM, ERR, FG, MUTED, OK, RAISED, SEL, SURF, WARN, IconBtn, RoundBtn,
                         ThinScroll, mono, ui)

from . import __version__ as VERSION
SCALE = 1.0


def px(n):
    return int(round(n * SCALE))


def resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, name)


class Studio:
    def __init__(self, root, intro=False):
        global SCALE
        self.root, self.intro = root, intro
        W.init_fonts(root)
        SCALE = W.SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
        root.title("FLINT Studio")
        root.configure(bg=BORDER)
        self.editors_, self.active, self.by_id = [], None, {}
        self.folder, self.proc, self.q, self.iq = None, None, queue.Queue(), queue.Queue()
        self.run_problem, self.prob_rows, self.t0 = None, {}, 0
        self.maxed, self.normal_geo, self._minimized = False, None, False
        self.side_mode, self.bottom_mode = "explorer", "output"
        self.w_diag = intel.Worker("diag", intel.diagnostics, self.iq)            # background language workers
        self.w_comp = intel.Worker("complete", intel.complete_job, self.iq)
        self.style()
        self.shell = tk.Frame(root, bg=BG)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)
        self.build_titlebar()
        self.build_status()
        self.build_body()
        self.bind_keys()
        self.show_welcome()
        self.setup_chrome()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self.poll()

    def style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=SURF, fieldbackground=SURF, foreground=FG, rowheight=px(26), borderwidth=0,
                    bordercolor=SURF, lightcolor=SURF, darkcolor=SURF, font=ui(10))
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.map("Treeview", background=[("selected", SEL)], foreground=[("selected", FG)])
        s.configure("Treeview.Heading", background=SURF, foreground=DIM, borderwidth=0, font=ui(9, "bold"))

    # =========================================================== window chrome (custom title bar)
    def build_titlebar(self):
        h = px(38)
        self.titlebar = tb = tk.Frame(self.shell, bg=SURF, height=h)
        tb.pack(fill="x"); tb.pack_propagate(False)
        logo = tk.Canvas(tb, width=px(40), height=h, bg=SURF, highlightthickness=0)
        logo.pack(side="left")
        c = lambda *pts: [v * SCALE for v in pts]
        logo.create_polygon(c(12, 11, 25, 11, 28, 14, 28, 16, 18, 16, 18, 20, 26, 20, 26, 24, 18, 24, 18, 32, 12, 32), fill=ACC)
        logo.create_polygon(c(18, 16, 28, 16, 26, 18.5, 18, 18.5), fill=W.ACC_HI)
        for label, items in self.menus():
            b = tk.Label(tb, text=label, bg=SURF, fg=DIM, font=ui(10), padx=px(10))
            b.pack(side="left", fill="y")
            m = tk.Menu(self.root, tearoff=0, bg=SURF, fg=FG, activebackground=SEL, activeforeground=FG,
                        borderwidth=1, relief="flat", font=ui(10))
            for it in items:
                if it is None: m.add_separator()
                else: m.add_command(label=it[0], command=it[1], accelerator=it[2] if len(it) > 2 else "")
            b.bind("<Button-1>", lambda e, b=b, m=m: m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
            b.bind("<Enter>", lambda e, b=b: b.config(bg=RAISED, fg=FG)); b.bind("<Leave>", lambda e, b=b: b.config(bg=SURF, fg=DIM))
        IconBtn(tb, "close", self.quit, size=(px(46), h)).pack(side="right")
        self.btn_max = IconBtn(tb, "max", self.toggle_max, size=(px(46), h)); self.btn_max.pack(side="right")
        IconBtn(tb, "min", self.minimize, size=(px(46), h)).pack(side="right")
        tk.Frame(tb, width=px(8), bg=SURF).pack(side="right")
        stop = tk.Label(tb, text="Stop", bg=SURF, fg=DIM, font=ui(9, "bold"), padx=px(10), cursor="hand2")
        stop.pack(side="right"); stop.bind("<Button-1>", lambda e: self.stop())
        stop.bind("<Enter>", lambda e: stop.config(fg=FG)); stop.bind("<Leave>", lambda e: stop.config(fg=DIM))
        self.btn_run = RoundBtn(tb, "▶  Run", self.run, width=px(86), height=px(26), outer=SURF)
        self.btn_run.pack(side="right", padx=px(6))
        self.title_lbl = tk.Label(tb, text="FLINT Studio", bg=SURF, fg=DIM, font=ui(9))
        self.title_lbl.pack(side="left", expand=True)
        for w in (tb, logo, self.title_lbl):
            w.bind("<ButtonPress-1>", self._drag_start); w.bind("<B1-Motion>", self._drag_move)
            w.bind("<Double-Button-1>", lambda e: self.toggle_max())

    def menus(self):
        cur = lambda name: (lambda: self.active and getattr(self.active, name)())
        return [
            ("File", [("New File", self.new_file, "Ctrl+N"), ("New Project…", self.new_project), None,
                      ("Open File…", self.open_dialog, "Ctrl+O"), ("Open Folder…", self.open_folder_dialog, "Ctrl+Shift+O"), None,
                      ("Save", lambda: self.save(self.active), "Ctrl+S"), ("Save As…", lambda: self.save(self.active, True)),
                      ("Close Tab", self.close_current, "Ctrl+W"), None, ("Exit", self.quit)]),
            ("Edit", [("Undo", lambda: self.ev("<<Undo>>"), "Ctrl+Z"), ("Redo", lambda: self.ev("<<Redo>>"), "Ctrl+Y"), None,
                      ("Find…", cur("open_find"), "Ctrl+F"),
                      ("Toggle Comment", lambda: self.active and self.active._toggle_comment(None), "Ctrl+/"),
                      ("Trigger Suggestions", lambda: self.active and self.active.request_completion(True), "Ctrl+Space"),
                      ("Go to Definition", cur("goto_definition"), "F12")]),
            ("Run", [("Run File", self.run, "F5"), ("Stop", self.stop, "Shift+F5")]),
            ("View", [("Explorer", lambda: self.set_side("explorer"), "Ctrl+Shift+E"),
                      ("Search in Files", lambda: self.set_side("search"), "Ctrl+Shift+F"),
                      ("Toggle Side Bar", self.toggle_side, "Ctrl+B"), ("Toggle Panel", self.toggle_bottom, "Ctrl+J"), None,
                      ("Sound Effects On/Off", lambda: self.toggle_setting("sound", "Sound effects"), ""),
                      ("Intro / Outro Animation On/Off", lambda: self.toggle_setting("intro", "Intro and outro animation"), "")]),
            ("Help", [("Interactive Guide (opens in your browser)", self.open_guide),
                      ("Language Reference", lambda: self.open_doc("GETTING_STARTED.md")),
                      ("Module Reference", lambda: self.open_doc("modules.md")),
                      ("windows Module Reference", lambda: self.open_doc("windows-module.md")), None,
                      ("About FLINT Studio", lambda: self.dialog("FLINT Studio", f"Version {VERSION}\nA modern IDE for the FLINT language.\nSource files use the {EXT} extension."))]),
        ]

    GRIPS = (("e", "size_we", dict(relx=1, x=-3, y=10, relheight=1, height=-20, width=3)),
             ("w", "size_we", dict(x=0, y=10, relheight=1, height=-20, width=3)),
             ("s", "size_ns", dict(rely=1, y=-3, x=10, relwidth=1, width=-20, height=3)),
             ("n", "size_ns", dict(x=10, y=0, relwidth=1, width=-20, height=3)),
             ("se", "size_nw_se", dict(relx=1, rely=1, x=-10, y=-10, width=10, height=10)),
             ("sw", "size_ne_sw", dict(rely=1, y=-10, width=10, height=10)),
             ("ne", "size_ne_sw", dict(relx=1, x=-10, width=10, height=10)),
             ("nw", "size_nw_se", dict(width=10, height=10)))

    @staticmethod
    def cursor_for(name):
        if os.name == "nt": return name
        return {"size_we": "sb_h_double_arrow", "size_ns": "sb_v_double_arrow", "size_nw_se": "bottom_right_corner",
                "size_ne_sw": "bottom_left_corner"}[name]

    def setup_chrome(self):
        r = self.root
        w, h = min(1400, r.winfo_screenwidth() - 80), min(860, r.winfo_screenheight() - 100)
        r.geometry(f"{w}x{h}+{(r.winfo_screenwidth() - w) // 2}+{(r.winfo_screenheight() - h) // 2}")
        r.minsize(px(760), px(480))
        try:
            self._icon = tk.PhotoImage(file=W.asset("flint.png")); r.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        r.update_idletasks()
        r.overrideredirect(True)
        r.bind("<Map>", self._on_map)
        self.grips = []
        for side, cur, place in self.GRIPS:
            g = tk.Frame(r, bg=BORDER, cursor=self.cursor_for(cur))
            g.bind("<ButtonPress-1>", self._rs_start); g.bind("<B1-Motion>", lambda e, s=side: self._rs_move(e, s))
            self.grips.append((g, place))
        self.show_grips(True)
        if not self.intro: r.after(150, self._fix_taskbar)

    def reveal(self):
        """Show the main window once the intro animation has finished."""
        self.root.deiconify(); self.root.lift(); self.root.after(80, self._fix_taskbar)

    def show_grips(self, on):
        for g, place in self.grips:
            if on: g.place(**place); g.lift()
            else: g.place_forget()

    def _fix_taskbar(self):
        """overrideredirect windows lose their taskbar button; give it back (Windows only)."""
        if os.name != "nt": return
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p; u.GetParent.argtypes = [ctypes.c_void_p]
            u.GetWindowLongW.restype = ctypes.c_long; u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
            hwnd = u.GetParent(self.root.winfo_id())
            u.SetWindowLongW(hwnd, -20, (u.GetWindowLongW(hwnd, -20) & ~0x80) | 0x40000)   # APPWINDOW, not TOOLWINDOW
            self.root.withdraw(); self.root.after(30, self.root.deiconify)
        except Exception:
            pass

    def minimize(self):
        self._minimized = True
        self.root.overrideredirect(False)
        self.root.iconify()

    def _on_map(self, e):
        if e.widget is self.root and self._minimized:
            self._minimized = False
            self.root.after(30, lambda: (self.root.overrideredirect(True), self._fix_taskbar()))

    def work_area(self):
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes
                r = wintypes.RECT()
                ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)      # SPI_GETWORKAREA
                return r.left, r.top, r.right - r.left, r.bottom - r.top
            except Exception:
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def toggle_max(self):
        r = self.root
        if not self.maxed:
            self.normal_geo = (r.winfo_width(), r.winfo_height(), r.winfo_x(), r.winfo_y())
            x, y, w, h = self.work_area()
            r.geometry(f"{w}x{h}+{x}+{y}")
        else:
            w, h, x, y = self.normal_geo
            r.geometry(f"{w}x{h}+{x}+{y}")
        self.maxed = not self.maxed
        self.btn_max.kind = "restore" if self.maxed else "max"; self.btn_max.paint(False)
        self.show_grips(not self.maxed)

    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        if self.maxed:
            frac = e.x_root / max(1, self.root.winfo_width())
            self.toggle_max()
            self._dx, self._dy = int(self.root.winfo_width() * frac), px(16)
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _rs_start(self, e):
        r = self.root
        self._rs = (e.x_root, e.y_root, r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height())

    def _rs_move(self, e, side):
        x0, y0, x, y, w, h = self._rs
        dx, dy, mw, mh = e.x_root - x0, e.y_root - y0, px(760), px(480)
        if "e" in side: w = max(mw, w + dx)
        if "s" in side: h = max(mh, h + dy)
        if "w" in side:
            nw = max(mw, w - dx); x += w - nw; w = nw
        if "n" in side:
            nh = max(mh, h - dy); y += h - nh; h = nh
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # =========================================================== layout
    def build_body(self):
        self.body = tk.Frame(self.shell, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.activity = tk.Frame(self.body, bg=SURF, width=px(48))
        self.activity.pack(side="left", fill="y"); self.activity.pack_propagate(False)
        self.act_btns = {}
        for mode, kind in (("explorer", "files"), ("search", "search")):
            b = IconBtn(self.activity, kind, lambda m=mode: self.set_side(m), bg=SURF, hover=RAISED, size=(px(48), px(46)))
            b.pack(); self.act_btns[mode] = b
        tk.Frame(self.body, bg=BORDER, width=1).pack(side="left", fill="y")
        self.hpane = tk.PanedWindow(self.body, orient="horizontal", sashwidth=3, bg=BORDER, bd=0, sashrelief="flat")
        self.hpane.pack(side="left", fill="both", expand=True)
        self.side = tk.Frame(self.hpane, bg=SURF, width=px(260))
        self.build_explorer(); self.build_search()
        self.hpane.add(self.side, minsize=px(160))
        self.vpane = tk.PanedWindow(self.hpane, orient="vertical", sashwidth=3, bg=BORDER, bd=0, sashrelief="flat")
        self.hpane.add(self.vpane, stretch="always", minsize=px(300))
        main = tk.Frame(self.vpane, bg=BG)
        self.tabbar = tk.Frame(main, bg=SURF, height=px(36)); self.tabbar.pack(fill="x"); self.tabbar.pack_propagate(False)
        tk.Frame(main, bg=BORDER, height=1).pack(fill="x")
        self.editor_area = tk.Frame(main, bg=BG); self.editor_area.pack(fill="both", expand=True)
        self.vpane.add(main, stretch="always", minsize=px(160))
        self.bottom = tk.Frame(self.vpane, bg=BG)
        self.build_bottom()
        self.vpane.add(self.bottom, minsize=px(80), height=px(210))
        self.set_side("explorer")

    def side_header(self, parent, title, actions=()):
        f = tk.Frame(parent, bg=SURF, height=px(34)); f.pack(fill="x"); f.pack_propagate(False)
        tk.Label(f, text=title, bg=SURF, fg=DIM, font=ui(8, "bold"), padx=px(14)).pack(side="left")
        for txt, cmd in actions:
            b = tk.Label(f, text=txt, bg=SURF, fg=DIM, font=ui(12), padx=px(8), cursor="hand2")
            b.pack(side="right"); b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, b=b: b.config(fg=FG)); b.bind("<Leave>", lambda e, b=b: b.config(fg=DIM))

    def build_explorer(self):
        self.p_explorer = tk.Frame(self.side, bg=SURF)
        self.side_header(self.p_explorer, "EXPLORER", [("⟳", lambda: self.folder and self.refresh_tree()), ("＋", self.explorer_new_file)])
        box = tk.Frame(self.p_explorer, bg=SURF); box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, show="tree", columns=("path",), displaycolumns=(), selectmode="browse")
        sb = ThinScroll(box, "vertical", self.tree.yview, bg=SURF)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewOpen>>", self.tree_open); self.tree.bind("<Double-1>", self.tree_dbl)
        self.empty_lbl = tk.Label(self.p_explorer, text="No folder open\n\nOpen a folder or create a project\nto browse its files.",
                                  bg=SURF, fg=MUTED, font=ui(10), justify="center")
        self.empty_lbl.place(relx=0.5, rely=0.4, anchor="center")

    def build_search(self):
        self.p_search = tk.Frame(self.side, bg=SURF)
        self.side_header(self.p_search, "SEARCH")
        self.search_var = tk.StringVar()
        e = self.search_entry = tk.Entry(self.p_search, textvariable=self.search_var, bg=BG, fg=FG, insertbackground=FG, relief="flat",
                                         font=ui(10), highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACC)
        e.pack(fill="x", padx=px(12), pady=(0, px(8)), ipady=px(4)); e.bind("<Return>", lambda ev: self.do_search())
        self.search_info = tk.Label(self.p_search, text="", bg=SURF, fg=DIM, font=ui(9), anchor="w", padx=px(14))
        self.search_info.pack(fill="x")
        self.search_tree = ttk.Treeview(self.p_search, show="tree", columns=("loc",), displaycolumns=())
        self.search_tree.pack(fill="both", expand=True); self.search_tree.bind("<Double-1>", self.search_open)

    def set_side(self, mode):
        if str(self.side) not in self.hpane.panes(): self.hpane.add(self.side, before=self.vpane, minsize=px(160), width=px(260))
        self.side_mode = mode
        for name, panel in (("explorer", self.p_explorer), ("search", self.p_search)):
            panel.pack_forget(); self.act_btns[name].activate(name == mode)
        (self.p_explorer if mode == "explorer" else self.p_search).pack(fill="both", expand=True)
        if mode == "search": self.search_entry.focus_set()

    def toggle_side(self):
        if str(self.side) in self.hpane.panes(): self.hpane.forget(self.side)
        else: self.set_side(self.side_mode)

    def build_bottom(self):
        hdr = tk.Frame(self.bottom, bg=SURF, height=px(34)); hdr.pack(fill="x"); hdr.pack_propagate(False)
        self.tab_lbls = {}
        for key, text in (("output", "OUTPUT"), ("problems", "PROBLEMS")):
            f = tk.Frame(hdr, bg=SURF); f.pack(side="left")
            l = tk.Label(f, text=text, bg=SURF, fg=DIM, font=ui(8, "bold"), padx=px(14), cursor="hand2")
            l.pack(fill="both", expand=True, pady=(px(8), 0))
            u = tk.Frame(f, bg=SURF, height=2); u.pack(fill="x", side="bottom")
            l.bind("<Button-1>", lambda e, k=key: self.set_bottom(k)); self.tab_lbls[key] = (l, u)
        IconBtn(hdr, "x", self.toggle_bottom, bg=SURF, hover=RAISED, size=(px(34), px(34))).pack(side="right")
        tk.Frame(self.bottom, bg=BORDER, height=1).pack(fill="x")
        self.out_panel = tk.Frame(self.bottom, bg=BG)
        self.out = tk.Text(self.out_panel, bg=BG, fg=FG, font=mono(11), borderwidth=0, highlightthickness=0, padx=14, pady=8,
                           state="disabled", wrap="word")
        osb = ThinScroll(self.out_panel, "vertical", self.out.yview)
        self.out.configure(yscrollcommand=osb.set)
        for tag, col in (("err", ERR), ("dim", DIM), ("ok", OK)): self.out.tag_configure(tag, foreground=col)
        self.stdin = tk.Entry(self.out_panel, bg=SURF, fg=FG, insertbackground=FG, relief="flat", font=mono(11),
                              highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACC)
        self.stdin.pack(side="bottom", fill="x", padx=10, pady=6, ipady=4); self.stdin.bind("<Return>", self.send_stdin)
        osb.pack(side="right", fill="y"); self.out.pack(fill="both", expand=True)
        self.prob_panel = tk.Frame(self.bottom, bg=BG)
        self.prob = ttk.Treeview(self.prob_panel, columns=("sev", "msg", "file", "line"), show="headings", selectmode="browse")
        for c, wdt, txt in (("sev", 36, ""), ("msg", 640, "Message"), ("file", 150, "File"), ("line", 60, "Line")):
            self.prob.heading(c, text=txt, anchor="w"); self.prob.column(c, width=px(wdt), anchor="w", stretch=(c == "msg"))
        self.prob.tag_configure("error", foreground=ERR); self.prob.tag_configure("warning", foreground=WARN)
        psb = ThinScroll(self.prob_panel, "vertical", self.prob.yview)
        self.prob.configure(yscrollcommand=psb.set)
        psb.pack(side="right", fill="y"); self.prob.pack(fill="both", expand=True); self.prob.bind("<Double-1>", self.prob_open)
        self.set_bottom("output")

    def set_bottom(self, mode):
        if str(self.bottom) not in self.vpane.panes(): self.vpane.add(self.bottom, minsize=px(80), height=px(210))
        self.bottom_mode = mode
        for k, (l, u) in self.tab_lbls.items():
            l.config(fg=FG if k == mode else DIM); u.config(bg=ACC if k == mode else SURF)
        self.out_panel.pack_forget(); self.prob_panel.pack_forget()
        (self.out_panel if mode == "output" else self.prob_panel).pack(fill="both", expand=True)

    def toggle_bottom(self):
        if str(self.bottom) in self.vpane.panes(): self.vpane.forget(self.bottom)
        else: self.set_bottom(self.bottom_mode)

    def build_status(self):
        sb = tk.Frame(self.shell, bg=SURF, height=px(24)); sb.pack(fill="x", side="bottom"); sb.pack_propagate(False)
        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x", side="bottom")
        kw = dict(bg=SURF, fg=DIM, font=ui(9))
        self.st_err = tk.Label(sb, text="● 0", **kw); self.st_err.pack(side="left", padx=(px(12), px(4)))
        self.st_warn = tk.Label(sb, text="▲ 0", **kw); self.st_warn.pack(side="left", padx=px(4))
        self.st_msg = tk.Label(sb, text="Ready", **kw); self.st_msg.pack(side="left", padx=px(12))
        self.st_sig = tk.Label(sb, text="", bg=SURF, fg="#C8D3E6", font=mono(10)); self.st_sig.pack(side="left", padx=px(8))
        tk.Label(sb, text="UTF-8", **kw).pack(side="right", padx=px(12))
        tk.Label(sb, text="FLINT", **{**kw, "fg": ACC}).pack(side="right", padx=px(8))
        self.st_pos = tk.Label(sb, text="Ln 1, Col 1", **kw); self.st_pos.pack(side="right", padx=px(12))

    def status(self, s):
        self.st_msg.config(text=s)

    def set_position(self, ln, col):
        self.st_pos.config(text=f"Ln {ln}, Col {col}")

    def show_signature(self, sig):
        self.st_sig.config(text=sig[0] if sig else "")

    # =========================================================== dialogs
    def dialog(self, title, msg, buttons=("OK",), entry=None):
        """Dark modal dialog. Returns the clicked button label, or (with entry) the typed text / None."""
        win = tk.Toplevel(self.root)
        win.overrideredirect(True); win.configure(bg=BORDER)
        inner = tk.Frame(win, bg=SURF, padx=px(24), pady=px(20)); inner.pack(padx=1, pady=1)
        tk.Label(inner, text=title, bg=SURF, fg=FG, font=ui(12, "bold"), anchor="w").pack(fill="x")
        tk.Label(inner, text=msg, bg=SURF, fg=DIM, font=ui(10), anchor="w", justify="left", wraplength=px(380)).pack(fill="x", pady=(px(8), px(12)))
        result, var, ent = [None], tk.StringVar(value=entry or ""), None
        if entry is not None:
            ent = tk.Entry(inner, textvariable=var, bg=BG, fg=FG, insertbackground=FG, relief="flat", font=ui(10),
                           highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACC)
            ent.pack(fill="x", ipady=px(5), pady=(0, px(14))); ent.select_range(0, "end")
        row = tk.Frame(inner, bg=SURF); row.pack(fill="x")
        def pick(b):
            result[0] = (var.get() if b == buttons[0] else None) if ent is not None else b
            win.destroy()
        for i, b in enumerate(buttons):                       # first button = primary, packed rightmost
            primary = i == 0
            RoundBtn(row, b, lambda b=b: pick(b), bg=ACC if primary else RAISED, hover=W.ACC_HI if primary else BORDER,
                     fg="#0B0C0E" if primary else FG, outer=SURF, width=px(max(78, 9 * len(b) + 30)), height=px(30)).pack(side="right", padx=(px(8), 0))
        win.bind("<Escape>", lambda e: win.destroy())
        if ent is not None: win.bind("<Return>", lambda e: pick(buttons[0]))
        win.update_idletasks()
        r = self.root
        win.geometry(f"+{r.winfo_x() + (r.winfo_width() - win.winfo_reqwidth()) // 2}+{r.winfo_y() + px(120)}")
        win.transient(r); win.focus_force(); (ent or win).focus_set()
        try: win.grab_set()
        except tk.TclError: pass
        win.wait_window()
        return result[0]

    # =========================================================== tabs & welcome
    def bind_keys(self):
        for k, f in (("<Control-n>", self.new_file), ("<Control-o>", self.open_dialog), ("<Control-O>", self.open_folder_dialog),
                     ("<Control-s>", lambda: self.save(self.active)), ("<Control-w>", self.close_current),
                     ("<F5>", self.run), ("<Shift-F5>", self.stop), ("<Control-b>", self.toggle_side),
                     ("<Control-j>", self.toggle_bottom), ("<Control-E>", lambda: self.set_side("explorer")),
                     ("<Control-F>", lambda: self.set_side("search"))):
            self.root.bind(k, lambda e, f=f: (f(), "break")[1])

    def ev(self, name):
        if self.active:
            try: self.active.text.event_generate(name)
            except tk.TclError: pass

    def refresh_tabs(self):
        for w in self.tabbar.winfo_children(): w.destroy()
        for ed in self.editors_:
            on = ed is self.active
            bg = BG if on else SURF
            tab = tk.Frame(self.tabbar, bg=bg); tab.pack(side="left", fill="y")
            tk.Frame(tab, bg=ACC if on else SURF, height=2).pack(fill="x", side="top")
            lbl = tk.Label(tab, text=("● " if ed.dirty else "") + ed.title, bg=bg, fg=FG if on else DIM, font=ui(10), padx=px(14), cursor="hand2")
            lbl.pack(side="left", fill="y")
            IconBtn(tab, "x", lambda ed=ed: self.close_editor(ed), bg=bg, hover=RAISED, size=(px(26), px(30))).pack(side="left", padx=(0, px(6)))
            for w in (tab, lbl):
                w.bind("<Button-1>", lambda e, ed=ed: self.select(ed)); w.bind("<Button-2>", lambda e, ed=ed: self.close_editor(ed))

    def tab_dirty(self, ed):
        self.refresh_tabs()

    def select(self, ed):
        if self.active and self.active is not ed:
            self.active.close_popup(); self.active.pack_forget()
        self.hide_welcome()
        self.active = ed
        ed.pack(in_=self.editor_area, fill="both", expand=True)
        ed.text.focus_set(); ed.cursor_moved()
        self.refresh_tabs(); self.refresh_problems()
        self.title_lbl.config(text=f"{ed.title} — FLINT Studio")

    def add_editor(self, ed):
        self.editors_.append(ed); self.by_id[str(id(ed))] = ed
        self.select(ed)

    def show_welcome(self):
        if getattr(self, "welcome", None) is not None and self.welcome.winfo_exists():
            self.welcome.place(relx=0, rely=0, relwidth=1, relheight=1); self.welcome.lift(); return
        w = self.welcome = tk.Frame(self.editor_area, bg=BG)
        w.place(relx=0, rely=0, relwidth=1, relheight=1)
        box = tk.Frame(w, bg=BG); box.place(relx=0.5, rely=0.44, anchor="center")
        try:
            self._logo = tk.PhotoImage(file=W.asset("flint.png")).subsample(3, 3)
            tk.Label(box, image=self._logo, bg=BG).pack()
        except tk.TclError:
            pass
        tk.Label(box, text="FLINT Studio", bg=BG, fg=FG, font=ui(26, "bold")).pack(pady=(px(8), 0))
        tk.Label(box, text="Simple to learn. Built to be fast.", bg=BG, fg=DIM, font=ui(11)).pack(pady=(px(4), px(22)))
        row = tk.Frame(box, bg=BG); row.pack()
        RoundBtn(row, "New File", self.new_file, outer=BG, width=px(120), height=px(34)).pack(side="left", padx=6)
        for text, cmd in (("Open Folder", self.open_folder_dialog), ("New Project", self.new_project)):
            RoundBtn(row, text, cmd, bg=RAISED, hover=BORDER, fg=FG, outer=BG, width=px(120), height=px(34)).pack(side="left", padx=6)
        keys = tk.Frame(box, bg=BG); keys.pack(pady=(px(28), 0))
        for k, d in (("F5", "Run"), ("Ctrl+Space", "Suggestions"), ("F12", "Go to definition"), ("Ctrl+/", "Comment"), ("Ctrl+F", "Find")):
            tk.Label(keys, text=k, bg=RAISED, fg=FG, font=mono(9), padx=7, pady=2).pack(side="left", padx=(8, 3))
            tk.Label(keys, text=d, bg=BG, fg=DIM, font=ui(9)).pack(side="left")

    def hide_welcome(self):
        if getattr(self, "welcome", None) is not None: self.welcome.place_forget()

    # =========================================================== files & projects
    def new_file(self):
        self.add_editor(Editor(self.editor_area, self))

    def open_dialog(self):
        p = filedialog.askopenfilename(filetypes=[("FLINT files", f"*{EXT} *.flproj"), ("All files", "*.*")], initialdir=self.folder)
        if p: self.open_file(p)

    def open_file(self, path):
        path = os.path.abspath(path)
        for ed in self.editors_:
            if ed.path and os.path.abspath(ed.path) == path:
                self.select(ed); return ed
        try:
            with open(path, encoding="utf-8") as f: content = f.read()
        except (OSError, UnicodeDecodeError) as e:
            self.dialog("Cannot open file", f"{path}\n\n{e}"); return None
        ed = Editor(self.editor_area, self, path, content)
        if len(self.editors_) == 1 and not self.editors_[0].path and not self.editors_[0].dirty and self.editors_[0].get() == SAMPLE:
            self.discard(self.editors_[0])
        self.add_editor(ed)
        return ed

    def open_guide(self):
        p = resource(os.path.join("docs", "guide", "index.html"))
        if os.path.exists(p): webbrowser.open(pathlib.Path(p).resolve().as_uri())
        else: self.dialog("Guide not found", f"Expected: {p}")

    def open_doc(self, name):
        p = resource(os.path.join("docs", name))
        if os.path.exists(p): self.open_file(p)
        else: self.dialog("Documentation not found", f"Expected: {p}")

    def save(self, ed, as_new=False):
        if not ed: return False
        if as_new or not ed.path:
            p = filedialog.asksaveasfilename(defaultextension=EXT, initialfile=ed.title, initialdir=self.folder,
                                             filetypes=[("FLINT files", f"*{EXT}"), ("All files", "*.*")])
            if not p: return False
            ed.path, ed.title = p, os.path.basename(p)
        try:
            with open(ed.path, "w", encoding="utf-8", newline="\n") as f: f.write(ed.get())
        except OSError as e:
            self.dialog("Save failed", str(e)); return False
        ed.dirty = False
        self.refresh_tabs(); self.title_lbl.config(text=f"{ed.title} — FLINT Studio")
        if self.folder: self.refresh_tree()
        self.status("Saved " + ed.title)
        return True

    def discard(self, ed):
        ed.close_popup(); ed.pack_forget(); ed.destroy()
        if ed in self.editors_: self.editors_.remove(ed)
        self.by_id.pop(str(id(ed)), None)
        if ed is self.active: self.active = None

    def close_editor(self, ed):
        if ed.dirty:
            a = self.dialog("Unsaved changes", f"Save changes to {ed.title} before closing?", ("Save", "Don't save", "Cancel"))
            if a in (None, "Cancel"): return False
            if a == "Save" and not self.save(ed): return False
        idx = self.editors_.index(ed)
        self.discard(ed)
        if self.editors_: self.select(self.editors_[min(idx, len(self.editors_) - 1)])
        else:
            self.refresh_tabs(); self.refresh_problems(); self.show_welcome(); self.title_lbl.config(text="FLINT Studio")
        return True

    def close_current(self):
        if self.active: self.close_editor(self.active)

    def quit(self):
        for ed in list(self.editors_):
            if not self.close_editor(ed): return
        self.stop()
        self.leave()

    def leave(self):
        """Close for good: play the outro animation and jingle (unless switched off), then exit."""
        if os.environ.get("FLINT_NO_SPLASH") or not settings.load()["intro"]:
            self.root.destroy(); return
        self.root.withdraw()
        splash.Splash(self.root, "outro", on_done=self.root.destroy, scale=SCALE)

    def toggle_setting(self, key, label):
        st = settings.load(); st[key] = not st[key]; settings.save(st)
        self.status(f"{label} {'on' if st[key] else 'off'}")

    def open_folder_dialog(self):
        p = filedialog.askdirectory()
        if p: self.open_folder(p)

    def open_folder(self, path):
        self.folder = os.path.abspath(path)
        self.empty_lbl.place_forget()
        self.refresh_tree(); self.set_side("explorer")
        self.status(f"Opened {os.path.basename(self.folder)}")

    def refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        root = self.tree.insert("", "end", text="  " + (os.path.basename(self.folder) or self.folder).upper(), values=(self.folder,), open=True)
        self.populate(root)

    def populate(self, node):
        self.tree.delete(*self.tree.get_children(node))
        path = self.tree.set(node, "path")
        try: names = [n for n in os.listdir(path) if not n.startswith(".") and n != "__pycache__"]
        except OSError: return
        for n in sorted(names, key=lambda n: (not os.path.isdir(os.path.join(path, n)), n.lower())):
            full = os.path.join(path, n)
            isdir = os.path.isdir(full)
            icon = "▸  " if isdir else ("◆  " if n.lower().endswith(".flint") else "·  ")
            item = self.tree.insert(node, "end", text=" " + icon + n, values=(full,))
            if isdir: self.tree.insert(item, "end", text=".")

    def tree_open(self, _e):
        n = self.tree.focus()
        if n and os.path.isdir(self.tree.set(n, "path")): self.populate(n)

    def tree_dbl(self, _e):
        n = self.tree.focus()
        p = self.tree.set(n, "path") if n else ""
        if p and os.path.isfile(p): self.open_file(p)

    def explorer_new_file(self):
        if not self.folder:
            self.new_file(); return
        n = self.tree.focus()
        base = self.tree.set(n, "path") if n else self.folder
        if os.path.isfile(base): base = os.path.dirname(base)
        name = self.dialog("New file", f"Create in {os.path.basename(base)}:", ("Create", "Cancel"), entry="new_file" + EXT)
        if not name: return
        if not os.path.splitext(name)[1]: name += EXT
        path = os.path.join(base, name)
        if os.path.exists(path): self.dialog("Already exists", path); return
        try: open(path, "w", encoding="utf-8").close()
        except OSError as e:
            self.dialog("Cannot create file", str(e)); return
        self.refresh_tree(); self.open_file(path)

    def new_project(self):
        parent = filedialog.askdirectory(title="Choose where to create the project")
        if not parent: return
        name = self.dialog("New project", "Project name:", ("Create", "Cancel"), entry="MyProject")
        if not name: return
        if not re.fullmatch(r"[\w\- ]+", name):
            self.dialog("Invalid name", "Use letters, numbers, spaces, - and _ only."); return
        d = os.path.join(parent, name)
        if os.path.exists(d): self.dialog("Already exists", d); return
        info = "\n".join(f"{k}: {v[1]}" for k, v in templates.TEMPLATES.items())
        kind = self.dialog("Pick a template", info, ("Desktop App", "Game", "Website", "Console", "Empty", "Cancel"))
        if kind not in templates.TEMPLATES: return
        try: main = templates.create(kind, d, name)
        except OSError as e:
            self.dialog("Cannot create project", str(e)); return
        self.open_folder(d); self.open_file(main)

    # ----- search in files
    def do_search(self):
        q = self.search_var.get()
        if not q or not self.folder:
            self.search_info.config(text="Open a folder first" if not self.folder else ""); return
        self.search_info.config(text="Searching…")
        self.search_tree.delete(*self.search_tree.get_children())
        threading.Thread(target=self._search_thread, args=(self.folder, q), daemon=True).start()

    def _search_thread(self, folder, q):
        out, ql = [], q.lower()
        for dp, dn, fn in os.walk(folder):
            dn[:] = [d for d in dn if not d.startswith(".") and d != "__pycache__"]
            for f in fn:
                if not f.lower().endswith((EXT.lower(), ".flproj", ".md")): continue
                p = os.path.join(dp, f)
                try:
                    with open(p, encoding="utf-8") as fh:
                        for i, line in enumerate(fh, 1):
                            if ql in line.lower():
                                out.append((p, i, line.strip()[:120]))
                                if len(out) >= 500:
                                    self.q.put(("search", None, out)); return
                except (OSError, UnicodeDecodeError):
                    pass
        self.q.put(("search", None, out))

    def show_search(self, results):
        self.search_info.config(text=f"{len(results)} result(s)" + (" (limit reached)" if len(results) >= 500 else ""))
        for p, ln, text in results:
            self.search_tree.insert("", "end", text=f"  {os.path.relpath(p, self.folder)}:{ln}   {text}", values=(f"{p}|{ln}",))

    def search_open(self, _e):
        n = self.search_tree.focus()
        if n:
            p, ln = self.search_tree.set(n, "loc").rsplit("|", 1)
            ed = self.open_file(p)
            if ed: ed.goto(int(ln))

    # =========================================================== language intelligence (background workers)
    def intel_diag(self, ed):
        self.w_diag.submit(str(id(ed)), 0, {"src": ed.get()})

    def intel_complete(self, ed, token, line, col, force):
        base = os.path.dirname(ed.path) if ed.path else (self.folder or ".")
        self.w_comp.submit(str(id(ed)), token, {"src": ed.get(), "line": line, "col": col, "base_dir": base, "force": force})

    def refresh_problems(self):
        self.prob.delete(*self.prob.get_children())
        self.prob_rows = {}
        errs = warns = 0
        for ed in self.editors_:
            for d in ed.diag:
                sev = d["severity"]
                errs += sev == "error"; warns += sev == "warning"
                msg = d["message"] + (f"   — {d['hint']}" if d.get("hint") else "")
                iid = self.prob.insert("", "end", values=("●" if sev == "error" else "▲", msg, ed.title, d["line"]), tags=(sev,))
                self.prob_rows[iid] = (ed.path, ed, d["line"])
        if self.run_problem:
            path, line, msg = self.run_problem
            errs += 1
            iid = self.prob.insert("", "end", values=("●", "[runtime] " + msg, os.path.basename(path), line), tags=("error",))
            self.prob_rows[iid] = (path, None, line)
        self.st_err.config(text=f"● {errs}", fg=ERR if errs else DIM)
        self.st_warn.config(text=f"▲ {warns}", fg=WARN if warns else DIM)
        self.tab_lbls["problems"][0].config(text=f"PROBLEMS  {errs + warns}" if errs + warns else "PROBLEMS")

    def prob_open(self, _e):
        iid = self.prob.focus()
        if iid in self.prob_rows:
            path, ed, line = self.prob_rows[iid]
            ed = ed if ed in self.editors_ else (self.open_file(path) if path else None)
            if ed:
                self.select(ed); ed.goto(int(line))

    # =========================================================== running programs
    def flint_cmd(self):
        if getattr(sys, "frozen", False):
            exe = os.path.join(os.path.dirname(sys.executable), "flint.exe")
            if os.path.exists(exe): return [exe], {}
            self.dialog("flint.exe is missing", f"FLINT Studio runs programs with flint.exe.\nExpected it here:\n{exe}")
            return None, None
        return [sys.executable, "-m", "flint"], {"PYTHONPATH": os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}

    def out_write(self, s, tag=None):
        self.out.configure(state="normal"); self.out.insert("end", s, tag); self.out.see("end"); self.out.configure(state="disabled")

    def run(self):
        ed = self.active
        if not ed or not self.save(ed): return
        self.stop()
        cmd, extra = self.flint_cmd()
        if cmd is None: return
        self.out.configure(state="normal"); self.out.delete("1.0", "end"); self.out.configure(state="disabled")
        self.run_problem = None; self.refresh_problems(); self.set_bottom("output")
        self.out_write(f"> flint run {ed.title}\n", "dim")
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", **extra)
        try:
            p = self.proc = subprocess.Popen(cmd + ["run", ed.path], cwd=os.path.dirname(os.path.abspath(ed.path)), env=env,
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             creationflags=0x08000000 if os.name == "nt" else 0)
        except OSError as e:
            self.out_write(f"Could not start FLINT: {e}\n", "err"); return
        self.t0, self.run_file, self.out_text = time.time(), ed.path, []
        self.status("Running " + ed.title); self.btn_run.retext("● Running")
        threading.Thread(target=self.reader, args=(p,), daemon=True).start()

    def reader(self, p):
        dec = codecs.getincrementaldecoder("utf-8")("replace")
        while True:
            b = p.stdout.read1(4096)
            if not b: break
            self.q.put(("data", p, dec.decode(b)))
        self.q.put(("done", p, p.wait()))

        def poll(self):
        try:
            while True:
                kind, p, val = self.q.get_nowait()

                if kind == "search":
                    self.show_search(val)

                elif kind == "data" and p is self.proc:
                    self.out_text.append(val)

                    for line in val.splitlines(True):
                        self.out_write(
                            line,
                            "err" if line.startswith(
                                ("error:", "  -->", "  hint:")
                            ) else None
                        )

                elif kind == "done" and p is self.proc:
                    self.finish(val)

        except queue.Empty:
            pass

        try:
            while True:
                name, key, token, result = self.iq.get_nowait()
                ed = self.by_id.get(key)

                if ed is None or ed not in self.editors_:
                    continue

                if "crash" in result:
                    self.status(
                        "Language service error: " + result["crash"]
                    )
                    continue

                if name == "diag":
                    ed.apply_diag(result)
                    self.refresh_problems()
                else:
                    ed.on_completion(token, result)

        except queue.Empty:
            pass

        self.root.after(25, self.poll)

    def finish(self, code):
        txt = "".join(self.out_text)

        # Normalize Windows and Unix line endings.
        txt = txt.replace("\r\n", "\n").replace("\r", "\n")

        # Extract the error, file location, line and optional hint.
        pattern = (
            r"error: (.*)\n"
            r"\s+--> (.*):(\d+)"
            r"(?:\n\s+hint: (.*))?"
        )

        match = re.search(pattern, txt)

        if match and code != 0:
            message = match.group(1)

            if match.group(4):
                message += " — " + match.group(4)

            self.run_problem = (
                self.run_file,
                int(match.group(3)),
                message
            )

            self.refresh_problems()

        self.out_write(
            f"\nProcess exited with code {code} "
            f"({time.time() - self.t0:.2f}s)\n",
            "ok" if code == 0 else "err"
        )

        self.status("Finished" if code == 0 else "Failed")
        self.btn_run.retext("▶  Run")
        self.proc = None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.out_write("\n[stopped]\n", "dim")
            self.btn_run.retext("▶  Run")

        self.proc = None

    def send_stdin(self, _e):
        if self.proc and self.proc.poll() is None:
            s = self.stdin.get()

            try:
                self.proc.stdin.write((s + "\n").encode())
                self.proc.stdin.flush()
            except OSError:
                pass

            self.out_write(s + "\n", "dim")

        self.stdin.delete(0, "end")

def enable_dpi_awareness():
    if os.name != "nt": return
    try:
        import ctypes
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError): ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main(argv=None):
    enable_dpi_awareness()
    root = tk.Tk()
    args = sys.argv[1:] if argv is None else argv

    def open_args(app):
        for a in args:
            if os.path.isdir(a): app.open_folder(a)
            elif os.path.isfile(a): app.open_file(a)

    if settings.load()["intro"] and not os.environ.get("FLINT_NO_SPLASH"):
        root.withdraw()
        W.init_fonts(root)
        state = {"app": None, "done": False}

        def reveal():
            if state["app"] and state["done"]: state["app"].reveal()

        def build():
            state["app"] = Studio(root, intro=True); open_args(state["app"]); reveal()
        splash.Splash(root, "intro", on_done=lambda: (state.update(done=True), reveal()), scale=max(1.0, root.winfo_fpixels("1i") / 96.0))
        root.after(250, build)
    else:
        open_args(Studio(root))
    root.mainloop()
