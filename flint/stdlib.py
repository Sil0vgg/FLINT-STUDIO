import math as _m, os, random as _r, shutil
from .errors import FlintError
from . import winapi


from .runtime import Namespace, fmt, rep, type_name, RUNTIME, call_flint  # shared with native libraries


def convert(v, to):
    try:
        if to == "integer": return int(float(v)) if isinstance(v, str) and "." in v else int(v)
        if to == "float": return float(v)
        if to == "string": return fmt(v)
        if to == "boolean": return bool(v) if not isinstance(v, str) else v.lower() == "true"
    except (ValueError, TypeError):
        raise FlintError(f"Cannot convert {rep(v)} to {to}")
    raise FlintError(f"Unknown type '{to}'", None, "Use integer, float, string or boolean.")


def _range(a, b=None, step=1):
    if b is None: a, b = 0, a
    if step == 0: raise FlintError("range() step cannot be 0")
    return list(range(a, b, step))


def _assert(c, msg="Assertion failed"):
    if not c: raise FlintError(f"assert: {msg}")


def _panic(msg="panic"):
    raise FlintError(f"panic: {fmt(msg)}")


def _format(s, *args):
    for a in args:
        if "{}" not in s: break
        s = s.replace("{}", fmt(a), 1)
    return s


def _need_num(x, fn):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise FlintError(f"{fn}() needs a number but got {type_name(x)}")
    return x


def _sqrt(x):
    if _need_num(x, "sqrt") < 0: raise FlintError("sqrt() of a negative number")
    return _m.sqrt(x)


def _round(x, n=0):
    return int(round(x)) if n == 0 else round(x, n)


MATH = {"sqrt": _sqrt, "pow": lambda a, b: _m.pow(a, b) if isinstance(a, float) or isinstance(b, float) or b < 0 else a ** b,
        "sin": _m.sin, "cos": _m.cos, "tan": _m.tan, "floor": lambda x: _m.floor(x),
        "ceil": lambda x: _m.ceil(x), "round": _round, "random": _r.random, "abs": abs,
        "min": min, "max": max, "pi": _m.pi, "e": _m.e,
        "randint": lambda a, b: _r.randint(a, b)}

STRINGS = {"upper": lambda s: s.upper(), "lower": lambda s: s.lower(), "trim": lambda s: s.strip(),
           "replace": lambda s, a, b: s.replace(a, b), "split": lambda s, d=" ": s.split(d),
           "join": lambda sep, items: sep.join(fmt(i) for i in items),
           "contains": lambda s, x: x in s, "find": lambda s, x: s.find(x), "format": _format}


def _read(p):
    try:
        with open(p, encoding="utf-8") as f: return f.read()
    except OSError as e:
        raise FlintError(f"Cannot read '{p}': {e.strerror}")


def _write(p, t, mode="w"):
    try:
        with open(p, mode, encoding="utf-8") as f: f.write(t)
    except OSError as e:
        raise FlintError(f"Cannot write '{p}': {e.strerror}")


def _delete(p):
    try:
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    except OSError as e:
        raise FlintError(f"Cannot delete '{p}': {e.strerror}")


FILESYSTEM = {"read": _read, "write": _write, "append": lambda p, t: _write(p, t, "a"),
              "delete": _delete, "exists": os.path.exists, "mkdir": lambda p: os.makedirs(p, exist_ok=True),
              "list": lambda p: sorted(os.listdir(p))}

from .libs import basics as _basics, gui as _gui, net as _net
MODULES = {"math": MATH, "strings": STRINGS, "filesystem": FILESYSTEM, "windows": winapi.EXPORTS,
           "time": _basics.TIME, "json": _basics.JSON, "audio": _basics.AUDIO, "http": _net.HTTP, "web": _net.WEB,
           "graphics": _gui.GRAPHICS, "ui": _gui.UI}

BUILTINS = {"type": type_name, "length": lambda v: len(v), "range": _range, "convert": convert,
            "assert": _assert, "panic": _panic, "format": _format, "input": lambda p="": input(p),
            **{k: v for k, v in MATH.items() if k not in ("min", "max", "abs", "pi", "e")},
            "abs": abs, "min": min, "max": max, "upper": STRINGS["upper"], "lower": STRINGS["lower"],
            "trim": STRINGS["trim"], "replace": STRINGS["replace"], "split": STRINGS["split"],
            "join": STRINGS["join"]}


def _pop(l, i=-1):
    if not l: raise FlintError("pop() on an empty array")
    return l.pop(i)


def builtin_method(obj, name):
    if isinstance(obj, str):
        t = {"upper": obj.upper, "lower": obj.lower, "trim": obj.strip,
             "replace": lambda a, b: obj.replace(a, b), "split": lambda d=" ": obj.split(d),
             "contains": lambda x: x in obj, "find": lambda x: obj.find(x),
             "starts_with": obj.startswith, "ends_with": obj.endswith, "length": lambda: len(obj)}
    elif isinstance(obj, list):
        def sort():
            obj.sort(); return obj
        def rev():
            obj.reverse(); return obj
        t = {"push": lambda x: obj.append(x), "pop": lambda i=-1: _pop(obj, i),
             "length": lambda: len(obj), "contains": lambda x: x in obj,
             "join": lambda sep="": sep.join(fmt(i) for i in obj), "sort": sort, "reverse": rev}
    elif isinstance(obj, dict):
        t = {"keys": lambda: list(obj.keys()), "values": lambda: list(obj.values()),
             "has": lambda k: k in obj, "get": lambda k, d=None: obj.get(k, d),
             "remove": lambda k: obj.pop(k, None), "length": lambda: len(obj)}
    else:
        t = {}
    if name not in t:
        raise FlintError(f"{type_name(obj)} has no member '{name}'")
    return t[name]
