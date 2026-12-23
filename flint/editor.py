"""The FLINT code editor widget (used by FLINT Studio)."""
import os
import re
import tkinter as tk

from .lexer import KEYWORDS
from .stdlib import BUILTINS
from .ui_widgets import (ACC, BG, BORDER, DIM, ERR, FG, MUTED, OK, RAISED, SEL, SURF, WARN, ThinScroll,
                         IconBtn, mono, ui)

EXT = ".FLINT"
SAMPLE = 'print("Hello, World!")\n'
TOKEN = re.compile(
    r"(?P<comment>#[^\n]*)"
    r"|(?P<string>\"(?:\\.|[^\"\\\n])*\"?|'(?:\\.|[^'\\\n])*'?)"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
    r"|(?P<word>[A-Za-z_]\w*)")
PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
KIND_STYLE = {"function": ("ƒ", "#E8D8A8"), "builtin": ("ƒ", "#7FB3C4"), "method": ("m", "#E8D8A8"),
              "variable": ("v", "#C8D3E6"), "param": ("p", "#C8D3E6"), "field": ("f", "#C8D3E6"),
              "class": ("C", "#D4A373"), "module": ("M", "#A9C08C"), "keyword": ("k", "#8FA8D8"),
              "snippet": ("▸", "#B49BD6"), "type": ("T", "#D4A373")}
NAV_KEYS = {"Up", "Down", "Left", "Right", "Return", "Tab", "Escape", "Shift_L", "Shift_R", "Control_L",
            "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Home", "End", "Prior", "Next"}


class Editor(tk.Frame):
    def __init__(self, master, app, path=None, content=SAMPLE):
        super().__init__(master, bg=BG)
        self.app, self.path, self.dirty = app, path, False
        self.title = os.path.basename(path) if path else "untitled" + EXT
        self.diag, self.symbols = [], []
        self.popup, self.items, self.token = None, [], 0
        self.want_popup, self.force = False, False
        self._hl = self._dg = self._cp = None
        self.gutter = tk.Canvas(self, width=52, bg=BG, highlightthickness=0)
        t = self.text = tk.Text(self, bg=BG, fg=FG, insertbackground=ACC, insertwidth=2, selectbackground=SEL,
                                selectforeground=FG, inactiveselectbackground=SEL, font=mono(12), undo=True,
                                wrap="none", borderwidth=0, highlightthickness=0, padx=10, pady=6,
                                spacing1=2, spacing3=2, maxundo=-1)
        self.vs = ThinScroll(self, "vertical", t.yview)
        self.hs = ThinScroll(self, "horizontal", t.xview)
        t.configure(yscrollcommand=self._yscroll, xscrollcommand=self.hs.set)
        self.gutter.grid(row=0, column=0, sticky="ns")
        t.grid(row=0, column=1, sticky="nsew")
        self.vs.grid(row=0, column=2, sticky="ns")
        self.hs.grid(row=1, column=1, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        for tag, opt in {"comment": {"foreground": "#5F6673"}, "string": {"foreground": "#A9C08C"},
                         "number": {"foreground": "#D4A373"}, "kw": {"foreground": "#8FA8D8"},
                         "def": {"foreground": "#E8D8A8"}, "builtin": {"foreground": "#7FB3C4"},
                         "errline": {"background": "#2A1A1F"}, "warnline": {"background": "#252014"},
                         "cur": {"background": "#14161A"}, "found": {"background": "#3D4A63"},
                         "bracket": {"background": "#2F3B52", "foreground": FG}}.items():
            t.tag_configure(tag, **opt)
        t.tag_lower("cur"); t.tag_raise("sel")
        t.bind("<<Modified>>", self._modified)
        t.bind("<Return>", self._return)
        t.bind("<Tab>", self._tab); t.bind("<Shift-Tab>", lambda e: self._indent_sel(-1))
        t.bind("<BackSpace>", self._backspace)
        t.bind("<KeyPress>", self._keypress)
        t.bind("<KeyRelease>", self._keyrelease)
        t.bind("<Control-space>", lambda e: self.request_completion(True))
        t.bind("<Control-slash>", self._toggle_comment)
        t.bind("<Control-f>", lambda e: self.open_find())
        t.bind("<F12>", lambda e: self.goto_definition())
        for seq, fn in (("<Control-o>", app.open_dialog), ("<Control-n>", app.new_file),
                        ("<Control-b>", app.toggle_side), ("<Control-j>", app.toggle_bottom)):
            t.bind(seq, lambda e, f=fn: (f(), "break")[1])
        t.bind("<Control-Button-1>", self._ctrl_click)
        t.bind("<ButtonRelease-1>", lambda e: self.cursor_moved(), add="+")
        t.bind("<Button-1>", lambda e: self.close_popup(), add="+")
        for k in ("<Up>", "<Down>", "<Escape>"): t.bind(k, self._popup_nav)
        t.bind("<Configure>", lambda e: self.redraw_gutter())
        t.bind("<MouseWheel>", lambda e: (self.redraw_gutter(), None)[1], add="+")
        self._build_findbar()
        self.set_content(content)

    # ------------------------------------------------------------------ content
    def get(self):
        return self.text.get("1.0", "end-1c")

    def set_content(self, s):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", s)
        self.text.edit_reset(); self.text.edit_modified(False)
        self.dirty = False
        self.highlight(); self.app.intel_diag(self); self.redraw_gutter()

    def _modified(self, _e=None):
        if not self.text.edit_modified(): return
        self.text.edit_modified(False)
        self.dirty = True
        self.app.tab_dirty(self)
        for j in (self._hl, self._dg):
            if j: self.after_cancel(j)
        self._hl = self.after(50, self.highlight)
        self._dg = self.after(250, lambda: self.app.intel_diag(self))
        self.redraw_gutter()

    # ------------------------------------------------------------------ highlighting
    def highlight(self):
        t = self.text
        for tag in ("comment", "string", "number", "kw", "def", "builtin"): t.tag_remove(tag, "1.0", "end")
        prev = None
        for m in TOKEN.finditer(self.get()):
            kind, w = m.lastgroup, m.group()
            if kind == "word":
                kind = "kw" if w in KEYWORDS else "def" if prev in ("function", "class") else "builtin" if (w in BUILTINS or w == "print") else None
                prev = w
            else:
                prev = None
            if kind: t.tag_add(kind, f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    def apply_diag(self, result):
        t = self.text
        t.tag_remove("errline", "1.0", "end"); t.tag_remove("warnline", "1.0", "end")
        self.diag = result.get("items", [])
        self.symbols = result.get("symbols", self.symbols)
        last = int(t.index("end-1c").split(".")[0])
        for d in self.diag:
            ln = min(max(d["line"] or 1, 1), last)
            t.tag_add("errline" if d["severity"] == "error" else "warnline", f"{ln}.0", f"{ln}.0 lineend+1c")
        self.redraw_gutter()

    # ------------------------------------------------------------------ gutter & cursor
    def redraw_gutter(self):
        g, t = self.gutter, self.text
        g.delete("all")
        digits = len(str(int(t.index("end-1c").split(".")[0])))
        g.configure(width=13 * max(digits, 2) + 26)
        w = int(g["width"])
        marks = {}
        for d in self.diag:
            if marks.get(d["line"]) != ERR: marks[d["line"]] = ERR if d["severity"] == "error" else WARN
        cur = int(t.index("insert").split(".")[0])
        i, prev = t.index("@0,0"), None
        while i != prev:
            dl = t.dlineinfo(i)
            if dl is None: break
            ln = int(i.split(".")[0])
            col = marks.get(ln)
            g.create_text(w - 12, dl[1] + dl[3] / 2, anchor="e", font=mono(11), text=str(ln),
                          fill=col or (FG if ln == cur else MUTED))
            if col: g.create_oval(9, dl[1] + dl[3] / 2 - 3, 15, dl[1] + dl[3] / 2 + 3, fill=col, outline="")
            prev, i = i, t.index(f"{i}+1line")

    def _yscroll(self, a, b):
        self.vs.set(a, b)
        self.redraw_gutter()

    def cursor_moved(self):
        t = self.text
        t.tag_remove("cur", "1.0", "end"); t.tag_add("cur", "insert linestart", "insert lineend+1c")
        t.tag_remove("bracket", "1.0", "end")
        self._match_bracket()
        ln, col = t.index("insert").split(".")
        self.app.set_position(int(ln), int(col) + 1)
        self.redraw_gutter()

    def _match_bracket(self):
        t = self.text
        close = {"(": ")", "[": "]", "{": "}"}
        for idx in ("insert-1c", "insert"):
            ch = t.get(idx, idx + "+1c")
            if not ch or ch not in "([{)]}":
                continue
            pos, depth = t.index(idx), 0
            if ch in close:
                for i, c in enumerate(t.get(pos, "end-1c")[:20000]):
                    depth += (c == ch) - (c == close[ch])
                    if depth == 0:
                        other = t.index(f"{pos}+{i}c")
                        break
                else:
                    return
            else:
                opener = {v: k for k, v in close.items()}[ch]
                for i, c in enumerate(t.get("1.0", pos + "+1c")[::-1][:20000]):
                    depth += (c == ch) - (c == opener)
                    if depth == 0:
                        other = t.index(f"{pos}-{i}c")
                        break
                else:
                    return
            t.tag_add("bracket", pos, f"{pos}+1c"); t.tag_add("bracket", other, f"{other}+1c")
            return

    # ------------------------------------------------------------------ typing behaviour
    def _return(self, _e):
        if self.popup: return self._accept()
        t = self.text
        line = t.get("insert linestart", "insert")
        indent = re.match(r" *", line).group()
        if line.rstrip().endswith(":"): indent += "    "
        before, after = t.get("insert-1c", "insert"), t.get("insert", "insert+1c")
        if before and before in "([{" and after == PAIRS.get(before):          # expand () / [] / {}
            t.insert("insert", "\n" + indent + "    \n" + indent); t.mark_set("insert", f"insert-1l lineend")
        else:
            t.insert("insert", "\n" + indent)
        t.see("insert")
        return "break"

    def _tab(self, _e):
        if self.popup: return self._accept()
        if self.text.tag_ranges("sel"): return self._indent_sel(1)
        self.text.insert("insert", "    ")
        return "break"

    def _indent_sel(self, d):
        t = self.text
        if t.tag_ranges("sel"): a, b = int(t.index("sel.first").split(".")[0]), int(t.index("sel.last").split(".")[0])
        else: a = b = int(t.index("insert").split(".")[0])
        for ln in range(a, b + 1):
            if d > 0: t.insert(f"{ln}.0", "    ")
            else: t.delete(f"{ln}.0", f"{ln}.{len(re.match(r' {0,4}', t.get(f'{ln}.0', f'{ln}.end')).group())}")
        return "break"

    def _toggle_comment(self, _e):
        t = self.text
        if t.tag_ranges("sel"): a, b = int(t.index("sel.first").split(".")[0]), int(t.index("sel.last").split(".")[0])
        else: a = b = int(t.index("insert").split(".")[0])
        lines = [t.get(f"{n}.0", f"{n}.end") for n in range(a, b + 1)]
        body = [l for l in lines if l.strip()]
        uncomment = bool(body) and all(l.lstrip().startswith("#") for l in body)
        pad = min((len(l) - len(l.lstrip()) for l in body), default=0)
        for n, l in zip(range(a, b + 1), lines):
            if not l.strip(): continue
            if uncomment:
                new = re.sub(r"^(\s*)# ?", r"\1", l, count=1)
            else:
                new = l[:pad] + "# " + l[pad:]
            t.delete(f"{n}.0", f"{n}.end"); t.insert(f"{n}.0", new)
        return "break"

    def _keypress(self, e):
        ch = e.char
        if not ch or e.state & 0x4 or len(ch) != 1: return None
        t = self.text
        nxt = t.get("insert", "insert+1c")
        if ch in ")]}\"'" and nxt == ch:                                   # type over a closer
            t.mark_set("insert", "insert+1c"); return "break"
        if ch in PAIRS:
            prev = t.get("insert-1c", "insert")
            if t.tag_ranges("sel"):
                s = t.get("sel.first", "sel.last")
                t.delete("sel.first", "sel.last"); t.insert("insert", ch + s + PAIRS[ch]); return "break"
            if ch in "\"'" and (prev.isalnum() or prev in "_"): return None
            if nxt == "" or nxt.isspace() or nxt in ")]}:,":
                t.insert("insert", ch + PAIRS[ch]); t.mark_set("insert", "insert-1c"); return "break"
        return None

    def _backspace(self, _e):
        t = self.text
        if t.tag_ranges("sel"): return None
        a, b = t.get("insert-1c", "insert"), t.get("insert", "insert+1c")
        if a and PAIRS.get(a) == b and b:
            t.delete("insert-1c", "insert+1c"); return "break"
        before = t.get("insert linestart", "insert")
        if before and not before.strip() and len(before) % 4 == 0:           # dedent one level
            t.delete("insert-4c", "insert"); return "break"
        return None

    def _keyrelease(self, e):
        self.cursor_moved()
        if e.keysym in ("Return", "Escape", "Tab") or e.state & 0x4: return
        ch = e.char
        if self.popup and e.keysym in ("Up", "Down"): return
        trig = bool(ch) and (ch.isalnum() or ch in "_.")
        if trig and ch != ".":
            m = re.search(r"[A-Za-z_]\w*$", self.text.get("insert linestart", "insert"))
            trig = bool(m) and len(m.group()) >= 2
        if not trig and e.keysym not in ("BackSpace",): self.close_popup()
        self.want_popup = trig
        self.request_completion(False)

    # ------------------------------------------------------------------ completion (driven by workers)
    def request_completion(self, force):
        self.force = self.force or force
        if force: self.want_popup = True
        if self._cp: self.after_cancel(self._cp)
        self._cp = self.after(60 if not force else 0, self._send_completion)
        return "break"

    def _send_completion(self):
        self.token += 1
        ln, col = (int(x) for x in self.text.index("insert").split("."))
        self.app.intel_complete(self, self.token, ln, col, self.force)
        self.force = False

    def on_completion(self, token, result):
        if token != self.token: return                                     # stale: user kept typing
        self.app.show_signature(result.get("sig"))
        items = result.get("items", [])
        if self.want_popup and items and self.app.active is self: self.show_popup(items)
        elif not items: self.close_popup()

    def show_popup(self, items):
        self.close_popup()
        t = self.text
        t.see("insert"); t.update_idletasks()
        bb = t.bbox("insert")
        if not bb: return
        x, y, _, h = bb
        pop = tk.Toplevel(self)
        pop.overrideredirect(True)
        try: pop.attributes("-topmost", True)
        except tk.TclError: pass
        frame = tk.Frame(pop, bg=BORDER, padx=1, pady=1); frame.pack()
        lb = tk.Listbox(frame, bg=SURF, fg=FG, selectbackground=SEL, selectforeground=FG, font=mono(11),
                        height=min(9, len(items)), width=min(64, max(34, max(len(i["label"]) + len(i["detail"]) + 8 for i in items))),
                        borderwidth=0, highlightthickness=0, activestyle="none", exportselection=False)
        for i, it in enumerate(items):
            badge, color = KIND_STYLE.get(it["kind"], ("•", DIM))
            lb.insert("end", f" {badge}  {it['label']:<{max(16, max(len(j['label']) for j in items) + 2)}}{it['detail']}")
            lb.itemconfig(i, foreground=color if it["kind"] != "variable" else FG)
        lb.selection_set(0); lb.pack()
        lb.bind("<Double-Button-1>", lambda e: self._accept())
        pop.update_idletasks()
        top = t.winfo_rooty() + y + h + 2
        if top + pop.winfo_reqheight() > t.winfo_screenheight() - 40:          # no room below: open above the cursor
            top = t.winfo_rooty() + y - pop.winfo_reqheight() - 2
        pop.geometry(f"+{t.winfo_rootx() + x}+{top}")
        self.popup, self.items = (pop, lb), items

    def _popup_nav(self, e):
        if not self.popup: return None
        if e.keysym == "Escape":
            self.close_popup(); return "break"
        lb = self.popup[1]
        cur = lb.curselection()[0]
        new = max(0, min(lb.size() - 1, cur + (1 if e.keysym == "Down" else -1)))
        lb.selection_clear(0, "end"); lb.selection_set(new); lb.see(new)
        return "break"

    def _accept(self):
        item = self.items[self.popup[1].curselection()[0]]
        self.close_popup()
        t = self.text
        m = re.search(r"[A-Za-z_]\w*$", t.get("insert linestart", "insert"))
        if m: t.delete(f"insert-{len(m.group())}c", "insert")
        indent = re.match(r" *", t.get("insert linestart", "insert")).group()
        text = item["insert"].replace("\n", "\n" + indent)
        t.insert("insert", text)
        if item["kind"] == "snippet":                                     # land on the first placeholder word
            first = re.search(r"\b(name|Name|params|condition|items|item|error)\b", text)
            if first:
                start = t.index(f"insert-{len(text)}c+{first.start()}c")
                t.tag_remove("sel", "1.0", "end"); t.tag_add("sel", start, f"{start}+{len(first.group())}c")
                t.mark_set("insert", f"{start}+{len(first.group())}c")
        return "break"

    def close_popup(self):
        if self.popup:
            self.popup[0].destroy()
            self.popup = None

    # ------------------------------------------------------------------ navigation
    def word_at(self, index="insert"):
        t = self.text
        line = t.get(f"{index} linestart", f"{index} lineend")
        col = int(t.index(index).split(".")[1])
        for m in re.finditer(r"[A-Za-z_]\w*", line):
            if m.start() <= col <= m.end(): return m.group()
        return None

    def goto_definition(self, word=None):
        word = word or self.word_at()
        line = None
        for name, _k, ln in self.symbols:
            if name == word: line = ln
        if line is None:
            self.app.status(f"No definition found for '{word}'" if word else "Place the cursor on a name first")
        else:
            self.goto(line)
        return "break"

    def _ctrl_click(self, e):
        self.goto_definition(self.word_at(f"@{e.x},{e.y}"))
        return "break"

    def goto(self, line):
        self.text.mark_set("insert", f"{line}.0")
        self.text.see("insert"); self.text.focus_set(); self.cursor_moved()

    # ------------------------------------------------------------------ find bar
    def _build_findbar(self):
        fb = self.findbar = tk.Frame(self, bg=RAISED, highlightbackground=BORDER, highlightthickness=1)
        self.find_var = tk.StringVar()
        e = self.find_entry = tk.Entry(fb, textvariable=self.find_var, bg=SURF, fg=FG, insertbackground=FG, width=24,
                                       relief="flat", font=ui(10), highlightthickness=1, highlightbackground=BORDER,
                                       highlightcolor=ACC)
        e.pack(side="left", padx=(8, 4), pady=6, ipady=3)
        self.find_info = tk.Label(fb, text="", bg=RAISED, fg=DIM, font=ui(9), width=9)
        self.find_info.pack(side="left")
        for txt, cmd in (("↑", lambda: self.find_next(-1)), ("↓", lambda: self.find_next(1))):
            b = tk.Label(fb, text=txt, bg=RAISED, fg=FG, font=ui(11), padx=6, cursor="hand2")
            b.pack(side="left"); b.bind("<Button-1>", lambda ev, c=cmd: c())
        IconBtn(fb, "x", self.close_find, bg=RAISED, hover=BORDER, size=(28, 30)).pack(side="left", padx=(2, 4))
        e.bind("<Return>", lambda ev: self.find_next(1)); e.bind("<Shift-Return>", lambda ev: self.find_next(-1))
        e.bind("<Escape>", lambda ev: self.close_find())
        self.find_var.trace_add("write", lambda *a: self._find_highlight())

    def open_find(self):
        self.findbar.place(relx=1.0, x=-24, y=10, anchor="ne")
        sel = self.text.get("sel.first", "sel.last") if self.text.tag_ranges("sel") else ""
        if sel and "\n" not in sel: self.find_var.set(sel)
        self.find_entry.focus_set(); self.find_entry.select_range(0, "end")
        self._find_highlight()
        return "break"

    def close_find(self):
        self.findbar.place_forget()
        self.text.tag_remove("found", "1.0", "end")
        self.text.focus_set()

    def _find_highlight(self):
        t, q = self.text, self.find_var.get()
        t.tag_remove("found", "1.0", "end")
        if not q:
            self.find_info.config(text=""); return
        n, pos = 0, "1.0"
        while n < 2000:
            pos = t.search(q, pos, "end", nocase=True)
            if not pos: break
            t.tag_add("found", pos, f"{pos}+{len(q)}c"); pos = f"{pos}+{len(q)}c"; n += 1
        self.find_info.config(text=f"{n} found" if n else "No results", fg=DIM if n else ERR)

    def find_next(self, direction):
        t, q = self.text, self.find_var.get()
        if not q: return
        if direction > 0:
            pos = t.search(q, "insert", "end", nocase=True) or t.search(q, "1.0", "insert", nocase=True)
        else:
            pos = t.search(q, "insert-1c", "1.0", backwards=True, nocase=True) or t.search(q, "end", "insert", backwards=True, nocase=True)
        if pos:
            end = f"{pos}+{len(q)}c"
            t.mark_set("insert", end if direction > 0 else pos); t.see(pos)
            t.tag_remove("sel", "1.0", "end"); t.tag_add("sel", pos, end)
