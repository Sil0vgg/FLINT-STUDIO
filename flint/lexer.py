import re
from .errors import FlintError

KEYWORDS = {"function", "class", "if", "elif", "else", "while", "for", "in",
            "return", "import", "try", "catch", "throw", "break", "continue",
            "and", "or", "not", "true", "false", "null", "pass", "global"}
NUM = re.compile(r"\d+\.\d+|\d+")
NAME = re.compile(r"[A-Za-z_]\w*")
OPS2 = ("==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "%=", "**", "//", "->")
OPS1 = "+-*/%=<>()[]{},:."
ESC = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'", "0": "\0"}


class Tok:
    __slots__ = ("kind", "val", "line")

    def __init__(self, kind, val, line):
        self.kind, self.val, self.line = kind, val, line

    def __repr__(self):
        return f"Tok({self.kind},{self.val!r},{self.line})"


def tokenize(src):
    toks, indents, depth = [], [0], 0
    for ln, raw in enumerate(src.replace("\r\n", "\n").split("\n"), 1):
        n, i, emitted = len(raw), 0, False
        if depth == 0:
            j = col = 0
            while j < n and raw[j] in " \t":
                col += 4 if raw[j] == "\t" else 1
                j += 1
            if j >= n or raw[j] == "#":
                continue
            if col > indents[-1]:
                indents.append(col)
                toks.append(Tok("INDENT", None, ln))
            else:
                while col < indents[-1]:
                    indents.pop()
                    toks.append(Tok("DEDENT", None, ln))
                if col != indents[-1]:
                    raise FlintError("Inconsistent indentation", ln,
                                     "Use the same number of spaces for every line in a block.")
            i = j
        while i < n:
            c = raw[i]
            if c in " \t":
                i += 1
                continue
            if c == "#":
                break
            emitted = True
            if c.isdigit():
                m = NUM.match(raw, i)
                t = m.group()
                toks.append(Tok("NUM", float(t) if "." in t else int(t), ln))
                i = m.end()
            elif c in "\"'":
                q, i, buf = c, i + 1, []
                while True:
                    if i >= n:
                        raise FlintError("Unterminated string", ln, f"Add a closing {q}.")
                    ch = raw[i]
                    if ch == "\\" and i + 1 < n:
                        buf.append(ESC.get(raw[i + 1], raw[i + 1]))
                        i += 2
                    elif ch == q:
                        i += 1
                        break
                    else:
                        buf.append(ch)
                        i += 1
                toks.append(Tok("STR", "".join(buf), ln))
            elif c.isalpha() or c == "_":
                m = NAME.match(raw, i)
                w = m.group()
                toks.append(Tok("KW" if w in KEYWORDS else "NAME", w, ln))
                i = m.end()
            elif raw[i:i + 2] in OPS2:
                toks.append(Tok("OP", raw[i:i + 2], ln))
                i += 2
            elif c in OPS1:
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    depth = max(0, depth - 1)
                toks.append(Tok("OP", c, ln))
                i += 1
            else:
                raise FlintError(f"Unexpected character {c!r}", ln)
        if emitted and depth == 0:
            toks.append(Tok("NEWLINE", None, ln))
    last = len(src.split("\n"))
    if toks and toks[-1].kind != "NEWLINE":
        toks.append(Tok("NEWLINE", None, last))
    while len(indents) > 1:
        indents.pop()
        toks.append(Tok("DEDENT", None, last))
    toks.append(Tok("EOF", None, last))
    return toks
