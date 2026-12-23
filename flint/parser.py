from .errors import FlintError
from .lexer import tokenize

CMP = {"==", "!=", "<", ">", "<=", ">="}
AUG = {"=", "+=", "-=", "*=", "/=", "%="}


def desc(t):
    return {"NEWLINE": "end of line", "INDENT": "indentation", "DEDENT": "end of block",
            "EOF": "end of file"}.get(t.kind) or repr(t.val)


class Parser:
    def __init__(self, toks):
        self.t, self.p = toks, 0

    def peek(self, o=0):
        return self.t[min(self.p + o, len(self.t) - 1)]

    def next(self):
        t = self.peek()
        if t.kind != "EOF":
            self.p += 1
        return t

    def is_op(self, v, o=0):
        t = self.peek(o)
        return t.kind == "OP" and t.val == v

    def is_kw(self, v):
        t = self.peek()
        return t.kind == "KW" and t.val == v

    def accept_op(self, v):
        if self.is_op(v):
            self.p += 1
            return True
        return False

    def accept_kw(self, v):
        if self.is_kw(v):
            self.p += 1
            return True
        return False

    def expect_op(self, v, hint=None):
        t = self.peek()
        if not self.is_op(v):
            raise FlintError(f"Unexpected {desc(t)}; expected '{v}'", t.line, hint)
        return self.next()

    def expect_name(self, what):
        t = self.peek()
        if t.kind != "NAME":
            raise FlintError(f"Unexpected {desc(t)}; expected {what}", t.line)
        return self.next().val

    def end_stmt(self):
        t = self.peek()
        if t.kind == "NEWLINE":
            self.next()
        elif t.kind not in ("EOF", "DEDENT"):
            raise FlintError(f"Unexpected {desc(t)}; expected end of line", t.line,
                             "Each statement goes on its own line.")

    def program(self):
        body = []
        while self.peek().kind != "EOF":
            if self.peek().kind == "INDENT":
                raise FlintError("Unexpected indentation", self.peek().line,
                                 "Remove the leading spaces or add a block header like 'if ...:'.")
            body.append(self.stmt())
        return body

    def block(self, what):
        self.expect_op(":", f"{what} must end with ':'")
        t = self.peek()
        if t.kind != "NEWLINE":
            raise FlintError(f"Expected end of line after ':' but found {desc(t)}", t.line,
                             "Put the block body on the following indented lines.")
        self.next()
        if self.peek().kind != "INDENT":
            raise FlintError("Expected an indented block", self.peek().line,
                             "Indent the lines that belong to this block.")
        self.next()
        body = []
        while self.peek().kind not in ("DEDENT", "EOF"):
            body.append(self.stmt())
        if self.peek().kind == "DEDENT":
            self.next()
        return body

    def stmt(self):
        t = self.peek()
        ln = t.line
        if t.kind == "KW":
            k = t.val
            if k == "function":
                return self.func()
            if k == "class":
                self.next()
                name = self.expect_name("a class name")
                return ("class", ln, name, self.block("Class header"))
            if k == "if":
                self.next()
                arms = [(self.expr(), self.block("'if'"))]
                other = None
                while self.is_kw("elif"):
                    self.next()
                    arms.append((self.expr(), self.block("'elif'")))
                if self.accept_kw("else"):
                    other = self.block("'else'")
                return ("if", ln, arms, other)
            if k == "while":
                self.next()
                return ("while", ln, self.expr(), self.block("'while'"))
            if k == "for":
                self.next()
                var = self.expect_name("a loop variable")
                if not self.accept_kw("in"):
                    raise FlintError(f"Unexpected {desc(self.peek())}; expected 'in'", ln,
                                     "Write loops as: for item in collection:")
                return ("for", ln, var, self.expr(), self.block("'for'"))
            if k == "try":
                self.next()
                body = self.block("'try'")
                if not self.accept_kw("catch"):
                    raise FlintError("'try' needs a matching 'catch'", self.peek().line)
                var = self.expect_name("a name for the error")
                return ("try", ln, body, var, self.block("'catch'"))
            if k in ("return", "throw"):
                self.next()
                e = None
                if self.peek().kind not in ("NEWLINE", "EOF", "DEDENT"):
                    e = self.expr()
                self.end_stmt()
                return (k, ln, e)
            if k == "global":
                self.next()
                names = [self.expect_name("a variable name")]
                while self.accept_op(","):
                    names.append(self.expect_name("a variable name"))
                self.end_stmt()
                return ("global", ln, names)
            if k == "import":
                self.next()
                name = self.expect_name("a module name")
                self.end_stmt()
                return ("import", ln, name)
            if k in ("break", "continue", "pass"):
                self.next()
                self.end_stmt()
                return (k, ln)
        s = self.simple()
        self.end_stmt()
        return s

    def func(self):
        ln = self.next().line
        name = self.expect_name("a function name")
        self.expect_op("(")
        params = []
        while not self.is_op(")"):
            pn = self.expect_name("a parameter name")
            ty = default = None
            if self.accept_op(":"):
                ty = self.expect_name("a type")
            if self.accept_op("="):
                default = self.expr()
            params.append((pn, ty, default))
            if not self.accept_op(","):
                break
        self.expect_op(")")
        if self.accept_op("->"):
            self.expect_name("a return type")
        return ("func", ln, name, params, self.block("Function header"))

    def simple(self):
        t = self.peek()
        ln = t.line
        if t.kind == "NAME" and self.is_op(":", 1):
            self.next(); self.next()
            ty = self.expect_name("a type")
            self.expect_op("=", "Typed declarations look like: name: string = \"x\"")
            return ("assign", ln, ("name", ln, t.val), "=", self.expr(), ty)
        e = self.expr()
        o = self.peek()
        if o.kind == "OP" and o.val in AUG:
            if e[0] not in ("name", "index", "attr"):
                raise FlintError("Cannot assign to this expression", ln,
                                 "The left side must be a variable, an item like a[0], or a field like a.b.")
            self.next()
            return ("assign", ln, e, o.val, self.expr(), None)
        return ("expr", ln, e)

    # expressions
    def expr(self):
        l = self.and_()
        while self.is_kw("or"):
            ln = self.next().line
            l = ("or", ln, l, self.and_())
        return l

    def and_(self):
        l = self.not_()
        while self.is_kw("and"):
            ln = self.next().line
            l = ("and", ln, l, self.not_())
        return l

    def not_(self):
        if self.is_kw("not"):
            ln = self.next().line
            return ("un", ln, "not", self.not_())
        return self.cmp()

    def cmp(self):
        l = self.arith()
        while True:
            t = self.peek()
            if (t.kind == "OP" and t.val in CMP) or (t.kind == "KW" and t.val == "in"):
                self.next()
                l = ("bin", t.line, t.val, l, self.arith())
            else:
                return l

    def arith(self):
        l = self.term()
        while self.peek().kind == "OP" and self.peek().val in ("+", "-"):
            t = self.next()
            l = ("bin", t.line, t.val, l, self.term())
        return l

    def term(self):
        l = self.unary()
        while self.peek().kind == "OP" and self.peek().val in ("*", "/", "//", "%"):
            t = self.next()
            l = ("bin", t.line, t.val, l, self.unary())
        return l

    def unary(self):
        if self.is_op("-"):
            ln = self.next().line
            return ("un", ln, "-", self.unary())
        return self.power()

    def power(self):
        l = self.postfix()
        if self.is_op("**"):
            ln = self.next().line
            return ("bin", ln, "**", l, self.unary())
        return l

    def postfix(self):
        e = self.primary()
        while True:
            t = self.peek()
            if self.is_op("("):
                self.next()
                args, kw = [], []
                while not self.is_op(")"):
                    if self.peek().kind == "NAME" and self.is_op("=", 1):
                        n = self.next().val
                        self.next()
                        kw.append((n, self.expr()))
                    else:
                        args.append(self.expr())
                    if not self.accept_op(","):
                        break
                self.expect_op(")", "Close the argument list with ')'.")
                e = ("call", t.line, e, args, kw)
            elif self.is_op("["):
                self.next()
                i = self.expr()
                self.expect_op("]")
                e = ("index", t.line, e, i)
            elif self.is_op("."):
                self.next()
                e = ("attr", t.line, e, self.expect_name("a member name"))
            else:
                return e

    def primary(self):
        t = self.next()
        ln = t.line
        if t.kind in ("NUM", "STR"):
            return ("lit", ln, t.val)
        if t.kind == "NAME":
            return ("name", ln, t.val)
        if t.kind == "KW" and t.val in ("true", "false", "null"):
            return ("lit", ln, {"true": True, "false": False, "null": None}[t.val])
        if t.kind == "OP" and t.val == "(":
            if self.accept_op(")"):
                return ("tuple", ln, [])
            e = self.expr()
            if self.is_op(","):
                items = [e]
                while self.accept_op(","):
                    if self.is_op(")"):
                        break
                    items.append(self.expr())
                self.expect_op(")")
                return ("tuple", ln, items)
            self.expect_op(")", "Add a closing ')'.")
            return e
        if t.kind == "OP" and t.val == "[":
            items = []
            while not self.is_op("]"):
                items.append(self.expr())
                if not self.accept_op(","):
                    break
            self.expect_op("]", "Add a closing ']'.")
            return ("list", ln, items)
        if t.kind == "OP" and t.val == "{":
            pairs = []
            while not self.is_op("}"):
                k = self.expr()
                self.expect_op(":", "Map entries look like key: value")
                pairs.append((k, self.expr()))
                if not self.accept_op(","):
                    break
            self.expect_op("}", "Add a closing '}'.")
            return ("map", ln, pairs)
        hint = "Expected an expression (a value, variable, or call)."
        if t.kind == "OP" and t.val == ":":
            hint += " If you meant to assign a value, use '=' instead of ':'."
        raise FlintError(f"Unexpected {desc(t)}", ln, hint)


def parse(src):
    return Parser(tokenize(src)).program()
