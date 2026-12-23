"""Shared runtime helpers for the interpreter and native (Python-implemented) FLINT libraries."""
import functools
import threading

from .errors import FlintError

_local = threading.local()


class _Runtime:
    """Per-thread handle on the running interpreter, so native code can call back into FLINT functions."""
    @property
    def interp(self):
        return getattr(_local, "interp", None)

    @interp.setter
    def interp(self, v):
        _local.interp = v


RUNTIME = _Runtime()


def call_flint(fn, *args, **kw):
    """Call a FLINT function/closure/method (or a native callable) from native code."""
    if RUNTIME.interp is None:
        raise FlintError("No FLINT program is running")
    return RUNTIME.interp.call(fn, list(args), kw, None)


def accepts_args(fn):
    """How many positional arguments a FLINT function takes (so handlers may omit unused parameters)."""
    p = getattr(fn, "params", None)
    return len(p) if p is not None else 99


def exporter(table, module):
    """Decorator: register fn in `table`, allow named args, and turn Python errors into FlintErrors."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            try:
                return fn(*a, **kw)
            except FlintError:
                raise
            except TypeError as e:
                raise FlintError(f"{module}.{fn.__name__}(): {e}")
            except OSError as e:
                raise FlintError(f"{module}.{fn.__name__}() failed: {e.strerror or e}")
        wrapper.accepts_kwargs = True
        table[fn.__name__] = wrapper
        return wrapper
    return deco


def native_method(fn, label):
    """Wrap a bound Python method so FLINT can call it with named arguments and gets FlintErrors, not tracebacks."""
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except FlintError:
            raise
        except (TypeError, ValueError) as e:
            raise FlintError(f"{label}(): {e}")
        except OSError as e:
            raise FlintError(f"{label}() failed: {e.strerror or e}")
    wrapper.accepts_kwargs = True
    return wrapper


class Namespace:
    def __init__(self, name, vars):
        self.name, self.vars = name, vars


def fmt(v):
    if v is None: return "null"
    if v is True: return "true"
    if v is False: return "false"
    if isinstance(v, str): return v
    if isinstance(v, list): return "[" + ", ".join(rep(x) for x in v) + "]"
    if isinstance(v, tuple): return "(" + ", ".join(rep(x) for x in v) + ")"
    if isinstance(v, dict): return "{" + ", ".join(f"{rep(k)}: {rep(x)}" for k, x in v.items()) + "}"
    if isinstance(v, float) and v == int(v) and abs(v) < 1e15: return f"{v:.1f}"
    if hasattr(v, "flint_str"): return v.flint_str()
    return str(v)


def rep(v):
    return '"' + v + '"' if isinstance(v, str) else fmt(v)


def type_name(v):
    if v is None: return "null"
    if isinstance(v, bool): return "boolean"
    if isinstance(v, int): return "integer"
    if isinstance(v, float): return "float"
    if isinstance(v, str): return "string"
    if isinstance(v, list): return "array"
    if isinstance(v, tuple): return "tuple"
    if isinstance(v, dict): return "map"
    if isinstance(v, Namespace): return "module"
    if hasattr(v, "flint_type"): return v.flint_type()
    return "function"


