class FlintError(Exception):
    def __init__(self, msg, line=None, hint=None):
        super().__init__(msg)
        self.msg, self.line, self.hint = msg, line, hint

    def render(self, filename="<input>"):
        loc = f"{filename}:{self.line}" if self.line else filename
        out = f"error: {self.msg}\n  --> {loc}"
        if self.hint:
            out += f"\n  hint: {self.hint}"
        return out


class FlintThrow(Exception):
    def __init__(self, value):
        self.value = value


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass
