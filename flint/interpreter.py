import difflib, os, sys
from .errors import *
from .parser import parse
from .runtime import RUNTIME
from .stdlib import Namespace, BUILTINS, MODULES, fmt, rep, type_name, builtin_method

sys.setrecursionlimit(30000)
EXTENSIONS = (".FLINT", ".flint")
TYPES = {"integer": int, "float": (int, float), "boolean": bool, "string": str, "array": list,
         "map": dict, "tuple": tuple, "character": str}


class Env:
    __slots__ = ("vars", "parent", "instance", "module", "declared")

    def __init__(self, parent=None, vars=None, instance=False, module=False):
        self.vars = {} if vars is None else vars
        self.parent, self.instance, self.module, self.declared = parent, instance, module, None

    def module_env(self):
        e = self
        while e is not None and not e.module: e = e.parent
        return e

    def lookup(self, name):
        e = self
        while e:
            if name in e.vars: return e
            e = e.parent
        return None

    def names(self):
        out, e = set(), self
        while e:
            out |= set(e.vars); e = e.parent
        return out

    def assign(self, name, val):
        if self.declared and name in self.declared:
            self.module_env().vars[name] = val; return
        if name in self.vars:
            self.vars[name] = val; return
        e = self.parent
        while e is not None and e.instance:
            if name in e.vars:
                e.vars[name] = val; return
            e = e.parent
        self.vars[name] = val


class Func:
    def __init__(self, name, params, body, closure):
        self.name, self.params, self.body, self.closure = name, params, body, closure

    def flint_str(self): return f"<function {self.name}>"


class Bound:
    def __init__(self, obj, fn): self.obj, self.fn = obj, fn
    def flint_str(self): return f"<method {self.fn.name}>"


class Cls:
    def __init__(self, name, fields, methods, closure):
        self.name, self.fields, self.methods, self.closure = name, fields, methods, closure
    def flint_str(self): return f"<class {self.name}>"


class Obj:
    def __init__(self, cls): self.cls, self.fields = cls, {}
    def flint_type(self): return self.cls.name
    def flint_str(self):
        return f"<{self.cls.name} " + ", ".join(f"{k}={rep(v)}" for k, v in self.fields.items()) + ">"


class Interpreter:
    def __init__(self, out=print, base_dir="."):
        self.out, self.base_dir = out, base_dir
        self.globals = Env(vars=dict(BUILTINS), module=True)
        self.globals.vars["print"] = lambda *a: self.out(" ".join(fmt(x) for x in a))
        self.modules = {}
        RUNTIME.interp = self

    def run(self, src, filename="<input>"):
        self.exec_block(parse(src), self.globals)

    # ---- statements
    def exec_block(self, body, env):
        for s in body:
            self.ex(s, env)

    def ex(self, n, env):
        try:
            getattr(self, "x_" + n[0])(n, env)
        except FlintError as e:
            if e.line is None: e.line = n[1]
            raise
        except RecursionError:
            raise FlintError("Maximum recursion depth exceeded", n[1], "Check for a missing base case.")

    def x_expr(self, n, env): self.ev(n[2], env)
    def x_pass(self, n, env): pass

    def x_global(self, n, env):
        if env.module:
            raise FlintError("'global' only makes sense inside a function", n[1], "Top-level variables are already global.")
        if env.declared is None: env.declared = set()
        env.declared.update(n[2])
    def x_break(self, n, env): raise BreakSignal()
    def x_continue(self, n, env): raise ContinueSignal()

    def x_return(self, n, env):
        raise ReturnSignal(None if n[2] is None else self.ev(n[2], env))

    def x_throw(self, n, env): raise FlintThrow(None if n[2] is None else self.ev(n[2], env))

    def x_func(self, n, env): env.assign(n[2], Func(n[2], n[3], n[4], env))

    def x_class(self, n, env):
        fields, methods = [], {}
        for s in n[3]:
            if s[0] == "func": methods[s[2]] = Func(s[2], s[3], s[4], env)
            elif s[0] == "assign" and s[2][0] == "name": fields.append((s[2][2], s[4]))
            elif s[0] != "pass":
                raise FlintError("Classes may only contain fields and functions", s[1])
        env.assign(n[2], Cls(n[2], fields, methods, env))

    def x_import(self, n, env):
        name = n[2]
        if name in MODULES:
            env.vars[name] = Namespace(name, MODULES[name]); return
        path = next((os.path.join(self.base_dir, name + ext) for ext in EXTENSIONS
                     if os.path.exists(os.path.join(self.base_dir, name + ext))), None)
        if path is None:
            raise FlintError(f"Module '{name}' not found", n[1],
                             f"Built-in modules: {', '.join(sorted(MODULES))}. Or create '{name}.FLINT' next to your script.")
        if name not in self.modules:
            menv = Env(parent=self.globals, module=True)
            with open(path, encoding="utf-8") as f: self.exec_block(parse(f.read()), menv)
            self.modules[name] = Namespace(name, menv.vars)
        env.vars[name] = self.modules[name]

    def x_if(self, n, env):
        for cond, body in n[2]:
            if self.ev(cond, env):
                self.exec_block(body, env); return
        if n[3] is not None: self.exec_block(n[3], env)

    def x_while(self, n, env):
        while self.ev(n[2], env):
            try: self.exec_block(n[3], env)
            except BreakSignal: break
            except ContinueSignal: continue

    def x_for(self, n, env):
        it = self.ev(n[3], env)
        if isinstance(it, bool) or not isinstance(it, (int, list, tuple, str, dict)):
            raise FlintError(f"Cannot loop over {type_name(it)}", n[1])
        if isinstance(it, int): it = range(it)
        elif isinstance(it, dict): it = list(it)
        for v in list(it) if isinstance(it, list) else it:
            env.assign(n[2], v)
            try: self.exec_block(n[4], env)
            except BreakSignal: break
            except ContinueSignal: continue

    def x_try(self, n, env):
        try:
            self.exec_block(n[2], env)
        except FlintError as e:
            env.assign(n[3], e.msg); self.exec_block(n[4], env)
        except FlintThrow as e:
            env.assign(n[3], e.value); self.exec_block(n[4], env)

    def x_assign(self, n, env):
        tgt, op, val = n[2], n[3], self.ev(n[4], env)
        if op != "=":
            if tgt[0] == "name":
                nm = tgt[2]
                owner = env.lookup(nm)
                if owner is not None and owner is not env and not (env.declared and nm in env.declared) and nm not in env.vars:
                    e2, instance_ok = env.parent, False
                    while e2 is not None and e2 is not owner:
                        e2 = e2.parent
                    chain = env.parent
                    while chain is not None and chain.instance:                 # fields of the current object are fine
                        if chain is owner: instance_ok = True
                        chain = chain.parent
                    if not instance_ok:
                        raise FlintError(f"'{nm}' belongs to an outer scope, so '{nm} {op}' can't change it from inside this function", n[1],
                                         f"Add 'global {nm}' as the first line of the function (or use a different local name).")
            val = self.binop(op[0], self.ev(tgt, env), val, n[1])
        if n[5]:
            ok = TYPES.get(n[5])
            if ok is None: raise FlintError(f"Unknown type '{n[5]}'", n[1], f"Known types: {', '.join(TYPES)}")
            if n[5] == "float" and isinstance(val, int) and not isinstance(val, bool): val = float(val)
            if isinstance(val, bool) != (n[5] == "boolean") or not isinstance(val, ok):
                raise FlintError(f"Type mismatch: '{tgt[2]}' is declared {n[5]} but got {type_name(val)}", n[1])
        if tgt[0] == "name": env.assign(tgt[2], val)
        elif tgt[0] == "index":
            o, i = self.ev(tgt[2], env), self.ev(tgt[3], env)
            if isinstance(o, list):
                self.check_index(o, i, tgt[1]); o[i] = val
            elif isinstance(o, dict): o[i] = val
            else: raise FlintError(f"Cannot assign into {type_name(o)}", n[1])
        else:
            o = self.ev(tgt[2], env)
            if hasattr(o, "flint_set"): o.flint_set(tgt[3], val, n[1])
            elif not isinstance(o, Obj): raise FlintError(f"Cannot set a field on {type_name(o)}", n[1])
            else: o.fields[tgt[3]] = val

    # ---- expressions
    def ev(self, n, env):
        try:
            return getattr(self, "e_" + n[0])(n, env)
        except FlintError as e:
            if e.line is None: e.line = n[1]
            raise
        except (TypeError, ValueError, IndexError, KeyError, OverflowError) as e:
            raise FlintError(f"Invalid operation: {e}", n[1])

    def e_lit(self, n, env): return n[2]
    def e_list(self, n, env): return [self.ev(x, env) for x in n[2]]
    def e_tuple(self, n, env): return tuple(self.ev(x, env) for x in n[2])
    def e_map(self, n, env): return {self.ev(k, env): self.ev(v, env) for k, v in n[2]}

    def e_name(self, n, env):
        e = env.lookup(n[2])
        if e is None:
            close = difflib.get_close_matches(n[2], env.names(), 1)
            raise FlintError(f"Undefined variable '{n[2]}'", n[1], f"Did you mean '{close[0]}'?" if close else None)
        return e.vars[n[2]]

    def e_and(self, n, env):
        l = self.ev(n[2], env)
        return self.ev(n[3], env) if l else l

    def e_or(self, n, env):
        l = self.ev(n[2], env)
        return l if l else self.ev(n[3], env)

    def e_un(self, n, env):
        v = self.ev(n[3], env)
        if n[2] == "not": return not v
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise FlintError(f"Cannot negate {type_name(v)}")
        return -v

    def e_bin(self, n, env): return self.binop(n[2], self.ev(n[3], env), self.ev(n[4], env), n[1])

    def binop(self, op, a, b, line):
        if op in ("==", "!="):
            r = (a == b) and (isinstance(a, bool) == isinstance(b, bool))
            return r if op == "==" else not r
        if op == "in":
            if isinstance(b, (list, tuple, str, dict)):
                if isinstance(b, str) and not isinstance(a, str): raise FlintError("'in' on a string needs a string on the left")
                return a in b
            raise FlintError(f"Cannot use 'in' with {type_name(b)}")
        num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if op == "+":
            if num(a) and num(b): return a + b
            if isinstance(a, str) and isinstance(b, str): return a + b
            if isinstance(a, list) and isinstance(b, list): return a + b
            hint = "Use convert(x, \"string\") to join text and numbers." if isinstance(a, str) or isinstance(b, str) else None
            raise FlintError(f"Cannot add {type_name(a)} and {type_name(b)}", line, hint)
        if op == "*" and isinstance(a, (str, list)) and isinstance(b, int) and not isinstance(b, bool): return a * b
        if op in ("<", ">", "<=", ">=") and isinstance(a, str) and isinstance(b, str):
            return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
        if not (num(a) and num(b)):
            raise FlintError(f"Operator '{op}' cannot be used with {type_name(a)} and {type_name(b)}", line)
        if op in ("/", "//", "%") and b == 0: raise FlintError("Division by zero", line)
        return {"-": lambda: a - b, "*": lambda: a * b, "/": lambda: a / b, "//": lambda: a // b,
                "%": lambda: a % b, "**": lambda: a ** b, "<": lambda: a < b, ">": lambda: a > b,
                "<=": lambda: a <= b, ">=": lambda: a >= b}[op]()

    def check_index(self, o, i, line):
        if isinstance(i, bool) or not isinstance(i, int):
            raise FlintError(f"Index must be an integer, got {type_name(i)}", line)
        if not -len(o) <= i < len(o):
            raise FlintError(f"Index {i} out of range for length {len(o)}", line)

    def e_index(self, n, env):
        o, i = self.ev(n[2], env), self.ev(n[3], env)
        if isinstance(o, dict):
            if i not in o: raise FlintError(f"Key {rep(i)} not found in map", n[1])
            return o[i]
        if isinstance(o, (list, tuple, str)):
            self.check_index(o, i, n[1]); return o[i]
        raise FlintError(f"Cannot index {type_name(o)}", n[1])

    def e_attr(self, n, env):
        o, name = self.ev(n[2], env), n[3]
        if isinstance(o, Obj):
            if name in o.fields: return o.fields[name]
            if name in o.cls.methods: return Bound(o, o.cls.methods[name])
            raise FlintError(f"{o.cls.name} has no member '{name}'", n[1])
        if isinstance(o, Namespace):
            if name not in o.vars: raise FlintError(f"Module '{o.name}' has no member '{name}'", n[1])
            return o.vars[name]
        if hasattr(o, "flint_get"): return o.flint_get(name, n[1])
        return builtin_method(o, name)

    def e_call(self, n, env):
        f = self.ev(n[2], env)
        args = [self.ev(a, env) for a in n[3]]
        kw = {k: self.ev(v, env) for k, v in n[4]}
        return self.call(f, args, kw, n[1])

    def call(self, f, args, kw, line):
        if isinstance(f, Func): return self.call_func(f, args, kw, None)
        if isinstance(f, Bound): return self.call_func(f.fn, args, kw, f.obj)
        if isinstance(f, Cls):
            o = Obj(f)
            ienv = Env(f.closure, o.fields, True)
            for name, e in f.fields: o.fields[name] = self.ev(e, ienv)
            if "init" in f.methods: self.call_func(f.methods["init"], args, kw, o)
            elif args or kw: raise FlintError(f"{f.name} has no 'init' function but was given arguments", line)
            return o
        if callable(f):
            if kw and not getattr(f, "accepts_kwargs", False):
                raise FlintError("This built-in function does not accept named arguments", line)
            return f(*args, **kw)
        raise FlintError(f"{type_name(f)} is not callable", line)

    def call_func(self, f, args, kw, this):
        parent = Env(f.closure, this.fields, True) if this else f.closure
        env = Env(parent)
        if len(args) > len(f.params):
            raise FlintError(f"{f.name}() takes {len(f.params)} argument(s) but {len(args)} were given")
        names = [p[0] for p in f.params]
        for k in kw:
            if k not in names: raise FlintError(f"{f.name}() has no parameter named '{k}'")
        for i, (pn, ty, dflt) in enumerate(f.params):
            if i < len(args):
                if pn in kw: raise FlintError(f"{f.name}() got multiple values for '{pn}'")
                v = args[i]
            elif pn in kw: v = kw[pn]
            elif dflt is not None: v = self.ev(dflt, f.closure)
            else: raise FlintError(f"{f.name}() missing argument '{pn}'")
            if ty in TYPES:
                if ty == "float" and isinstance(v, int) and not isinstance(v, bool): v = float(v)
                if isinstance(v, bool) != (ty == "boolean") or not isinstance(v, TYPES[ty]):
                    raise FlintError(f"{f.name}(): parameter '{pn}' expects {ty} but got {type_name(v)}")
            env.vars[pn] = v
        try:
            self.exec_block(f.body, env)
        except ReturnSignal as r:
            return r.value
        return None
