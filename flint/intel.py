"""FLINT language intelligence: symbols, context-aware completion, signature help, diagnostics.

Everything here is pure functions over plain data, so it can run on background worker
threads (see Worker) while the editor stays responsive. The scanner is line-based and
tolerant of broken code, because most of the time the code you are typing does not parse yet.
"""
import inspect
import os
import re
import threading
from collections import Counter

from .errors import FlintError
from .lexer import KEYWORDS
from .parser import parse
from .libs import gui as _gui, net as _net
from .stdlib import BUILTINS, MODULES, rep

STR_M = {"upper": "upper()", "lower": "lower()", "trim": "trim()", "replace": "replace(old, new)",
         "split": 'split(separator = " ")', "contains": "contains(text)", "find": "find(text)",
         "starts_with": "starts_with(prefix)", "ends_with": "ends_with(suffix)", "length": "length()"}
LIST_M = {"push": "push(item)", "pop": "pop(index = -1)", "length": "length()", "contains": "contains(item)",
          "join": 'join(separator = "")', "sort": "sort()", "reverse": "reverse()"}
MAP_M = {"keys": "keys()", "values": "values()", "has": "has(key)", "get": "get(key, default = null)",
         "remove": "remove(key)", "length": "length()"}
WINDOW_M = {"set_text": "set_text(text)", "set_title": "set_title(title)", "pump": "pump(timeout_ms = 0)",
            "run": "run()", "close": "close()", "is_open": "is_open()"}
WIDGETS = {"label": {"text": "text (get/set)", "color": "color (set)", "background": "background (set)"},
           "button": {"text": "text (get/set)", "enabled": "enabled (get/set)", "on_click": "on_click (set a function)"},
           "input": {"get": "get()", "set": "set(text)", "clear": "clear()", "focus": "focus()", "text": "text (get/set)", "on_change": "on_change (set)", "on_enter": "on_enter (set)"},
           "text": {"get": "get()", "set": "set(text)", "append": "append(text)", "clear": "clear()", "text": "text (get/set)"},
           "checkbox": {"checked": "checked (get/set)", "text": "text", "on_change": "on_change (set)"},
           "slider": {"value": "value (get/set)", "on_change": "on_change (set)"}, "progress": {"value": "value 0.0 to 1.0 (get/set)"},
           "list": {"add": "add(item)", "remove": "remove(index)", "clear": "clear()", "items": "items()", "select": "select(index)", "selected": "selected (index or -1)",
                    "selected_item": "selected_item", "count": "count", "on_select": "on_select (set)"},
           "image": {"set": "set(path)"}, "canvas": {**_gui.DRAW_MEMBERS, "mouse_x": "mouse_x()", "mouse_y": "mouse_y()", "on_click": "on_click (set)"}}
TYPE_MEMBERS = {"string": STR_M, "array": LIST_M, "map": MAP_M, "window": WINDOW_M, "game": _gui.GAME_MEMBERS, "ui": _gui.UI_MEMBERS,
                "container": _gui.CONTAINER_MEMBERS, "server": _net.SERVER_MEMBERS, **WIDGETS}
UI_RESULT = {"label": "label", "button": "button", "input": "input", "text": "text", "checkbox": "checkbox", "slider": "slider", "list": "list",
             "progress": "progress", "image": "image", "canvas": "canvas", "row": "container", "column": "container", "card": "container"}
BUILTIN_FUNCS = dict(BUILTINS)
BUILTIN_FUNCS["print"] = lambda *values: None       # installed by the interpreter at runtime
TYPE_NAMES = ["integer", "float", "boolean", "string", "character", "array", "map", "tuple"]
SNIPPETS = {
    "function": ("function name(params):\n    ", "function … (snippet)"),
    "class": ("class Name:\n    field = 0\n\n    function init():\n        pass", "class … (snippet)"),
    "for": ("for item in items:\n    ", "for loop (snippet)"),
    "if": ("if condition:\n    ", "if … (snippet)"),
    "ifelse": ("if condition:\n    \nelse:\n    ", "if / else (snippet)"),
    "while": ("while condition:\n    ", "while loop (snippet)"),
    "try": ("try:\n    \ncatch error:\n    print(error)", "try / catch (snippet)"),
}
KIND_RANK = {"param": 0, "variable": 0, "field": 1, "function": 1, "class": 1, "method": 1, "module": 1,
             "builtin": 2, "type": 2, "snippet": 3, "keyword": 4}

FUNC = re.compile(r"^(\s*)function\s+(\w+)\s*\(([^)]*)\)?")
CLASS = re.compile(r"^(\s*)class\s+(\w+)")
IMPORT = re.compile(r"^\s*import\s+(\w+)")
FOR = re.compile(r"^(\s*)for\s+(\w+)\s+in\b")
CATCH = re.compile(r"^\s*catch\s+(\w+)")
ASSIGN = re.compile(r"^(\s*)(\w+)\s*(?::\s*(\w+)\s*)?=(?!=)\s*(.*)$")
WORD = re.compile(r"[A-Za-z_]\w*")


# ----------------------------------------------------------------------------- helpers
def callable_signature(name, fn):
    try:
        parts = []
        for p in inspect.signature(fn).parameters.values():
            if p.kind == p.VAR_POSITIONAL:
                parts.append("*" + p.name)
            elif p.kind == p.VAR_KEYWORD:
                continue
            elif p.default is p.empty:
                parts.append(p.name)
            else:
                parts.append(f"{p.name} = {rep(p.default)}" if p.default is not None else f"{p.name} = null")
        return f"{name}({', '.join(parts)})"
    except (TypeError, ValueError):
        return f"{name}(…)"


def split_params(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip(): out.append(cur.strip())
    return out


def param_names(s):
    return [re.match(r"\w+", p).group() for p in split_params(s) if re.match(r"\w+", p)]


def infer_type(expr, known, classes):
    e = expr.strip()
    if not e: return None
    if e[0] in "\"'": return "string"
    if re.fullmatch(r"-?\d+", e): return "integer"
    if re.fullmatch(r"-?\d+\.\d+", e): return "float"
    if e in ("true", "false"): return "boolean"
    if e[0] == "[": return "array"
    if e[0] == "{": return "map"
    if e[0] == "(": return "tuple"
    m = re.match(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\(", e)
    if m:
        f = m.group(1)
        if f in classes: return "instance:" + f
        if f == "windows.create_window": return "window"
        if f == "graphics.window": return "game"
        if f == "ui.window": return "ui"
        if f == "web.server": return "server"
        if "." in f:
            recv, meth = f.split(".")
            if known.get(recv) in ("ui", "container"): return UI_RESULT.get(meth)
        return {"input": "string", "upper": "string", "lower": "string", "trim": "string",
                "replace": "string", "join": "string", "format": "string", "split": "array",
                "range": "array", "length": "integer", "sqrt": "float", "sin": "float", "cos": "float",
                "tan": "float", "random": "float", "floor": "integer", "ceil": "integer",
                "round": "integer", "windows.get_processes": "array"}.get(f)
    if WORD.fullmatch(e): return known.get(e)
    return None


# ----------------------------------------------------------------------------- scanner
def scan(src):
    """Line-based symbol scan. Works on code that does not parse."""
    lines = src.split("\n")
    syms, classes, funcs, imports, known = [], {}, {}, [], {}
    stack = []                                           # dicts: indent, kind, name, syms

    def pop_to(indent, lineno):
        while stack and indent <= stack[-1]["indent"]:
            top = stack.pop()
            for sy in top["syms"]:
                sy["scope"] = (sy["scope"][0], lineno - 1)

    for i, raw in enumerate(lines, 1):
        t = raw.strip()
        if not t or t.startswith("#"): continue
        indent = len(raw) - len(raw.lstrip(" "))
        pop_to(indent, i)
        fn = next((s for s in reversed(stack) if s["kind"] in ("function", "method")), None)
        cls = stack[-1] if stack and stack[-1]["kind"] == "class" else None
        m = FUNC.match(raw)
        if m:
            name, params = m.group(2), m.group(3) or ""
            kind = "method" if cls else "function"
            entry = {"name": name, "kind": kind, "line": i, "type": None, "detail": f"({params})",
                     "scope": None if not cls else (i, i), "container": cls["name"] if cls else None}
            syms.append(entry)
            sc = {"indent": indent, "kind": kind, "name": name, "syms": []}
            for pn in param_names(params):
                p = {"name": pn, "kind": "param", "line": i, "type": None, "detail": "parameter",
                     "scope": (i, i), "container": name}
                syms.append(p); sc["syms"].append(p)
            stack.append(sc)
            if cls: classes[cls["name"]]["methods"][name] = params
            else: funcs[name] = {"params": params, "line": i}
            continue
        m = CLASS.match(raw)
        if m:
            classes[m.group(2)] = {"fields": {}, "methods": {}, "line": i}
            syms.append({"name": m.group(2), "kind": "class", "line": i, "type": None, "detail": "class",
                         "scope": None, "container": None})
            stack.append({"indent": indent, "kind": "class", "name": m.group(2), "syms": []})
            continue
        m = IMPORT.match(raw)
        if m:
            imports.append(m.group(1))
            syms.append({"name": m.group(1), "kind": "module", "line": i, "type": "module", "detail": "module",
                         "scope": None, "container": None})
            continue
        m = FOR.match(raw) or CATCH.match(raw)
        if m:
            name = m.group(2) if m.re is FOR else m.group(1)
            sy = {"name": name, "kind": "variable", "line": i, "type": None, "detail": "loop variable",
                  "scope": (i, i) if fn else None, "container": fn["name"] if fn else None}
            syms.append(sy)
            if fn: fn["syms"].append(sy)
            continue
        m = ASSIGN.match(raw)
        if m and m.group(2) not in KEYWORDS:
            name, ann, rhs = m.group(2), m.group(3), m.group(4)
            ty = ann if ann in TYPE_NAMES else infer_type(rhs, known, classes)
            if cls:
                classes[cls["name"]]["fields"][name] = ty
                syms.append({"name": name, "kind": "field", "line": i, "type": ty, "detail": f"field of {cls['name']}",
                             "scope": None, "container": cls["name"]})
            else:
                owner = next((s for s in reversed(stack) if s["kind"] == "method"), None)
                is_field = False
                if owner:
                    cname = next((s["name"] for s in reversed(stack) if s["kind"] == "class"), None)
                    is_field = cname and name in classes.get(cname, {}).get("fields", {})
                if not is_field:
                    sy = {"name": name, "kind": "variable", "line": i, "type": ty, "detail": ty or "variable",
                          "scope": (i, i) if fn else None, "container": fn["name"] if fn else None}
                    syms.append(sy)
                    if fn: fn["syms"].append(sy)
                    if ty: known[name] = ty
    pop_to(-1, len(lines) + 1)
    return {"symbols": syms, "classes": classes, "functions": funcs, "imports": imports, "types": known}


def visible(sym, line):
    sc = sym["scope"]
    return sc is None or sc[0] <= line <= sc[1]


def user_modules(base_dir):
    try:
        return sorted({os.path.splitext(f)[0] for f in os.listdir(base_dir)
                       if f.lower().endswith(".flint")})
    except OSError:
        return []


# ----------------------------------------------------------------------------- completion
def match_score(prefix, label):
    if not prefix: return 0
    p, l = prefix.lower(), label.lower()
    if l.startswith(p): return 0 if label.startswith(prefix) else 1
    parts = [x for x in re.split(r"_|(?<=[a-z])(?=[A-Z])", label) if x]
    if "".join(x[0].lower() for x in parts).startswith(p): return 2
    it = iter(l)
    return 3 if all(c in it for c in p) else None


def in_string_or_comment(text):
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == "\\": continue
            if ch == quote and text[i - 1:i] != "\\": quote = None
        elif ch in "\"'": quote = ch
        elif ch == "#": return True
    return quote is not None


def resolve_type(chain, a, line):
    """Type of a dotted expression like `p` or `app.window`."""
    parts = chain.split(".")
    head = parts[0]
    if head in a["imports"] or head in MODULES: ty = "module:" + head
    elif head in a["classes"]: ty = "class:" + head
    else:
        ty = None
        for s in reversed(a["symbols"]):
            if s["name"] == head and s["kind"] in ("variable", "param", "field") and visible(s, line) and s["type"]:
                ty = s["type"]; break
        ty = ty or a["types"].get(head)
    for part in parts[1:]:
        if ty and ty.startswith("instance:"):
            ty = a["classes"].get(ty[9:], {}).get("fields", {}).get(part)
        else:
            ty = None
    return ty


def member_items(ty, a, base_dir, prefix):
    items = []
    def add(label, kind, detail):
        sc = match_score(prefix, label)
        if sc is not None: items.append({"label": label, "kind": kind, "detail": detail, "insert": label, "sc": sc})
    if ty is None:
        for table in (STR_M, LIST_M, MAP_M):
            for k, v in table.items(): add(k, "method", v)
    elif ty.startswith("module:"):
        mod = ty[7:]
        if mod in MODULES:
            for k, v in MODULES[mod].items():
                add(k, "function" if callable(v) else "variable", callable_signature(k, v) if callable(v) else rep(v))
    elif ty.startswith("instance:") or ty.startswith("class:"):
        c = a["classes"].get(ty.split(":", 1)[1], {"fields": {}, "methods": {}})
        for k, t in c["fields"].items(): add(k, "field", t or "field")
        for k, p in c["methods"].items(): add(k, "method", f"{k}({p})")
    elif ty in TYPE_MEMBERS:
        for k, v in TYPE_MEMBERS[ty].items(): add(k, "method", v)
    return items


def completions(src, line, col, base_dir=".", force=False):
    lines = src.split("\n")
    text = lines[line - 1][:col] if 0 < line <= len(lines) else ""
    if in_string_or_comment(text): return []
    a = scan(src)
    items = []
    m = re.match(r"\s*import\s+(\w*)$", text)
    if m:
        for mod in sorted(set(MODULES) | set(user_modules(base_dir))):
            sc = match_score(m.group(1), mod)
            if sc is not None: items.append({"label": mod, "kind": "module", "detail": "module", "insert": mod, "sc": sc})
        return _finish(items, src)
    m = re.search(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\.(\w*)$", text)
    if m:
        return _finish(member_items(resolve_type(m.group(1), a, line), a, base_dir, m.group(2)), src)
    m = re.search(r":\s*(\w*)$", text)
    if m and re.match(r"\s*\w+\s*:\s*\w*$", text):
        return _finish([{"label": t, "kind": "type", "detail": "type", "insert": t, "sc": match_score(m.group(1), t)}
                        for t in TYPE_NAMES if match_score(m.group(1), t) is not None], src)
    pm = re.search(r"[A-Za-z_]\w*$", text)
    prefix = pm.group() if pm else ""
    if not prefix and not force: return []
    seen = set()
    def add(label, kind, detail, insert=None):
        sc = match_score(prefix, label)
        if sc is None or (label, kind) in seen or label == prefix and kind != "snippet": return
        seen.add((label, kind))
        items.append({"label": label, "kind": kind, "detail": detail, "insert": insert or label, "sc": sc})
    for s in a["symbols"]:
        if visible(s, line) and s["kind"] in ("variable", "param", "function", "class", "module"):
            d = s["detail"] if s["kind"] != "function" else f"{s['name']}{s['detail']}"
            add(s["name"], s["kind"], d)
    for name, fn in BUILTIN_FUNCS.items():
        add(name, "builtin", callable_signature(name, fn))
    for kw in sorted(KEYWORDS): add(kw, "keyword", "keyword")
    for label, (body, detail) in SNIPPETS.items(): add(label, "snippet", detail, body)
    for mod in MODULES: add(mod, "module", "built-in module")
    return _finish(items, src)


def _finish(items, src):
    freq = Counter(WORD.findall(src))
    items.sort(key=lambda it: (it["sc"], KIND_RANK.get(it["kind"], 5), -freq[it["label"]], it["label"]))
    return [{k: v for k, v in it.items() if k != "sc"} for it in items[:40]]


# ----------------------------------------------------------------------------- signature help
def signature_at(src, line, col, base_dir="."):
    lines = src.split("\n")
    text = lines[line - 1][:col] if 0 < line <= len(lines) else ""
    depth, quote, pos, commas = 0, None, None, []
    for i in range(len(text) - 1, -1, -1):          # find the innermost unclosed "("
        ch = text[i]
        if ch in ")]}": depth += 1
        elif ch in "([{":
            if depth == 0:
                if ch == "(": pos = i
                break
            depth -= 1
    if pos is None: return None
    inner, d, active = text[pos + 1:], 0, 0
    for ch in inner:
        if ch in "([{": d += 1
        elif ch in ")]}": d -= 1
        elif ch == "," and d == 0: active += 1
    m = re.search(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)$", text[:pos])
    if not m: return None
    chain = m.group(1)
    a = scan(src)
    if "." not in chain:
        if chain in a["functions"]: return f"{chain}({a['functions'][chain]['params']})", active
        if chain in a["classes"]: return f"{chain}({a['classes'][chain]['methods'].get('init', '')})", active
        if chain in BUILTIN_FUNCS: return callable_signature(chain, BUILTIN_FUNCS[chain]), active
        return None
    head, name = chain.rsplit(".", 1)
    ty = resolve_type(head, a, line)
    if ty and ty.startswith("module:") and ty[7:] in MODULES and name in MODULES[ty[7:]]:
        return callable_signature(f"{ty[7:]}.{name}", MODULES[ty[7:]][name]), active
    if ty and ty.startswith("instance:"):
        c = a["classes"].get(ty[9:], {"methods": {}})
        if name in c["methods"]: return f"{name}({c['methods'][name]})", active
    if ty in TYPE_MEMBERS and name in TYPE_MEMBERS[ty]: return TYPE_MEMBERS[ty][name], active
    return None


# ----------------------------------------------------------------------------- diagnostics
def _walk(n, reads, writes, inner_funcs):
    if isinstance(n, list):
        for x in n: _walk(x, reads, writes, inner_funcs)
        return
    if not isinstance(n, tuple) or not n: return
    k = n[0]
    if k == "name": reads.add(n[2]); return
    if k == "global":
        for nm in n[2]: writes["\1" + nm] = n[1]
        return
    if k == "func":
        for _, _, d in n[3]:
            if d is not None: _walk(d, reads, writes, inner_funcs)
        inner_funcs.append(n); return
    if k == "call":
        _walk(n[2], reads, writes, inner_funcs); _walk(n[3], reads, writes, inner_funcs)
        for _, v in n[4]: _walk(v, reads, writes, inner_funcs)
        return
    if k == "assign":
        t = n[2]
        if t[0] == "name":
            if n[3] != "=": reads.add(t[2])
            writes.setdefault(t[2], t[1])
        else:
            _walk(t[2:], reads, writes, inner_funcs)
        _walk(n[4], reads, writes, inner_funcs); return
    if k == "for":
        writes.setdefault("\0" + n[2], 0)
        _walk(n[3], reads, writes, inner_funcs); _walk(n[4], reads, writes, inner_funcs); return
    if k == "try":
        _walk(n[2], reads, writes, inner_funcs); _walk(n[4], reads, writes, inner_funcs); return
    for x in n[1:]: _walk(x, reads, writes, inner_funcs)


def _all_reads(n, acc):
    r, w, inner = set(), {}, []
    _walk(n, r, w, inner)
    acc |= r
    for f in inner: _all_reads(f[4], acc)


def _top_names(body, acc):
    for n in body:
        if not isinstance(n, tuple): continue
        if n[0] == "assign" and n[2][0] == "name": acc.add(n[2][2])
        elif n[0] == "for": acc.add(n[2]); _top_names(n[4], acc)
        elif n[0] == "if":
            for _, b in n[2]: _top_names(b, acc)
            if n[3]: _top_names(n[3], acc)
        elif n[0] in ("while",): _top_names(n[3], acc)
        elif n[0] == "try": _top_names(n[2], acc); _top_names(n[4], acc)
    return acc


def _check_func(fn, out, top):
    reads, writes, inner = set(), {}, []
    _walk(fn[4], reads, writes, inner)
    for f in inner: _all_reads(f[4], reads)
    declared = {k[1:] for k in writes if k.startswith("\1")}
    params = {p[0] for p in fn[3]}
    for name, ln in writes.items():
        if name[0] in "\0\1" or name in declared: continue
        if name in top and name not in params:
            out.append({"severity": "warning", "line": ln, "message": f"'{name}' here is a new local variable that hides the global '{name}'",
                        "hint": f"To change the global, add 'global {name}' as the first line of this function."})
        elif name not in reads and name not in params and not name.startswith("_"):
            out.append({"severity": "warning", "line": ln, "message": f"Variable '{name}' is assigned but never used",
                        "hint": "Remove it, or prefix the name with '_' if it is intentional."})
    for f in inner: _check_func(f, out, top)


def diagnostics(src):
    """Syntax error (if any) or lint warnings, plus a symbol list for go-to-definition."""
    a = scan(src)
    sym = [(s["name"], s["kind"], s["line"]) for s in a["symbols"] if s["kind"] in ("function", "class", "method", "module")]
    try:
        tree = parse(src)
    except FlintError as e:
        return {"items": [{"severity": "error", "line": e.line or 1, "message": e.msg, "hint": e.hint}], "symbols": sym}
    out = []
    top = _top_names(tree, set())
    for n in tree:
        if n[0] == "func": _check_func(n, out, top)
    used = set()
    _all_reads(tree, used)
    for n in tree:
        if n[0] == "import" and n[2] not in used:
            out.append({"severity": "warning", "line": n[1], "message": f"Module '{n[2]}' is imported but never used", "hint": None})
    out.sort(key=lambda d: d["line"])
    return {"items": out, "symbols": sym}


def find_definition(symbols, word):
    for name, kind, line in symbols:
        if name == word: return line
    return None


# ----------------------------------------------------------------------------- workers
class Worker(threading.Thread):
    """Background thread: keeps only the newest pending request per key, then posts results."""

    def __init__(self, name, handler, out):
        super().__init__(daemon=True, name=name)
        self.handler, self.out = handler, out
        self.cv, self.pending = threading.Condition(), {}
        self.start()

    def submit(self, key, token, payload):
        with self.cv:
            self.pending[key] = (token, payload)
            self.cv.notify()

    def run(self):
        while True:
            with self.cv:
                while not self.pending: self.cv.wait()
                key = next(iter(self.pending))
                token, payload = self.pending.pop(key)
            try: result = self.handler(**payload)
            except Exception as e:                       # a bug in analysis must never kill the worker
                result = {"crash": f"{type(e).__name__}: {e}"}
            self.out.put((self.name, key, token, result))


def complete_job(src, line, col, base_dir, force=False):
    return {"items": completions(src, line, col, base_dir, force), "sig": signature_at(src, line, col, base_dir)}
