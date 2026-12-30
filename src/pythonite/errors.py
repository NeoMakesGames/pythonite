"""Errors that are meant to be read by people learning to mod."""
from __future__ import annotations

import difflib
from pathlib import Path


class PythoniteError(Exception):
    """A problem with a clear message; shown without a Python traceback."""


class CompileError(PythoniteError):
    def __init__(self, message: str, node=None, hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.line = getattr(node, "lineno", None)
        self.col = getattr(node, "col_offset", None)
        self.end_col = getattr(node, "end_col_offset", None) if getattr(node, "end_lineno", None) == self.line else None
        self.path: Path | None = None
        self.only: str = ""             # the Minecraft versions it happens on, when not on all

    def at(self, node):
        if self.line is None:
            self.line, self.col = getattr(node, "lineno", None), getattr(node, "col_offset", None)
        return self

    def render(self) -> str:
        out = []
        path = self.path
        if path and path.is_absolute() and path.is_relative_to(Path.cwd()):
            path = path.relative_to(Path.cwd()).as_posix()
        where = f"{path}:{self.line}" if path and self.line else str(path or "")
        on = f" (only on Minecraft {self.only})" if self.only else ""
        out.append(f"error: {self.message}{on}" if not where else f"{where}: error: {self.message}{on}")
        if self.path and self.line and self.path.exists():
            lines = self.path.read_text(encoding="utf-8").splitlines()
            if 0 < self.line <= len(lines):
                src = lines[self.line - 1]
                n = str(self.line)
                out.append(f"  {n} | {src}")
                if self.col is not None:
                    width = max(1, (self.end_col or self.col + 1) - self.col)
                    out.append("  " + " " * len(n) + " | " + " " * self.col + "^" * width)
        if self.hint:
            out.append(f"  hint: {self.hint}")
        return "\n".join(out)


class CompileErrors(PythoniteError):
    built = ""        # the versions that did work

    def __init__(self, errors: list[CompileError]):
        self.errors = errors
        super().__init__(f"{len(errors)} error(s)")

    def render(self) -> str:
        n = len(self.errors)
        return "\n\n".join(e.render() for e in self.errors) + f"\n\n{n} error{'s' if n != 1 else ''}. " + (f"Built only for Minecraft {self.built}." if self.built else "Nothing was built.")


def did_you_mean(name: str, options) -> str | None:
    options = sorted({o for o in options if o and not o.startswith("<")})
    low = {}
    for o in options:
        low.setdefault(o.lower().replace("_", ""), o)
    key = name.lower().replace("_", "")
    if key in low:
        return low[key]
    m = difflib.get_close_matches(key, low, n=1, cutoff=0.72)
    return low[m[0]] if m else None


def suggest(name: str, options, prefix: str = "") -> str | None:
    s = did_you_mean(name, options)
    return f"did you mean `{prefix}{s}`?" if s else None
