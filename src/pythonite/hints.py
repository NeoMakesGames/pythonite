"""Writes the type hints that Pythonite already knows into your files, so that any editor can help you."""
from __future__ import annotations

import ast
from pathlib import Path

from . import names as N
from .index import T, unbox

SHORT = {v: k for k, v in N.TYPES.items()}
# Your function accepts the general name, and still gets everything the exact one can do.
SHORT |= {N.TYPES["ServerPlayer"]: "Player", N.TYPES["ServerWorld"]: "World", N.MC + "client/player/LocalPlayer": "Player", N.MC + "client/multiplayer/ClientLevel": "World"}
WORDS = {"java/lang/String": "str", "java/util/List": "list", "java/util/Map": "dict", "java/util/Set": "set", "java/util/ArrayList": "list", "java/lang/Object": None}


def name_of(t: T) -> tuple[str | None, set]:
    """How to write a type in Python, and the imports it needs: ("Player", set())."""
    t = unbox(t)
    if t.kind == "prim":
        return {"boolean": "bool", "double": "float", "char": "str", "long": "long", "float": "float", "void": "None"}.get(t.name, "int"), set()
    if t.kind != "class" or t.name.startswith(N.RT) and t.name not in SHORT:
        return None, set()
    need = set()
    if t.name in SHORT:
        n = SHORT[t.name]
    elif t.name in WORDS:
        n = WORDS[t.name]
        if n in ("list", "set", "dict") and not t.args or n is None:
            return n, need
    else:
        pkg, _, c = t.name.rpartition("/")
        need.add((pkg.replace("/", "."), c.split("$")[0]))
        n = c.replace("$", ".")
    args = [name_of(a) for a in t.args]
    if args and all(a for a, _ in args):
        n += f"[{', '.join(a for a, _ in args)}]"
        for _, x in args:
            need |= x
    return n, need


def functions(mod):
    yield from {id(f): f for f in [*mod.funcs.values(), *(g.func for g in mod.globals.values() if hasattr(g, "func"))]}.values()
    for c in mod.classes.values():
        yield from c.funcs.values()


def missing(prog, mod) -> list:
    """(argument node, hint, imports) for each parameter without a hint whose type is known."""
    out = []
    for f in functions(mod):
        if not isinstance(f.node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = f.node.args.args[1 if f.owner and not f.static else 0:]
        if f.params is None or len(f.params) != len(args):
            continue
        plain = len(f.node.args.args) - len(f.node.args.defaults)
        for a, (_, t, d) in zip(args, f.params):
            if a.annotation is None and (d is None or f.node.args.args.index(a) < plain):
                n, need = name_of(t)
                if n:
                    base = mod.pkg.replace("/", ".")            # classes of your own files
                    root = base[:len(base) - len(mod.name)]
                    need = {(p[len(root):] if p.startswith(root) else p, c) for p, c in need if p != base}
                    out.append((a, n, need))
    return out


def rewrite(src: str, todo: list) -> str:
    lines = src.split("\n")
    known = {a.asname or a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    imports, taken = set(), known - {"*"}
    for a, n, need in sorted(todo, key=lambda x: (-x[0].lineno, -x[0].col_offset)):
        if any(c in taken and (p, c) not in imports and c not in known for p, c in need):
            continue
        b = lines[a.lineno - 1].encode()
        at = a.col_offset + len(a.arg.encode())
        lines[a.lineno - 1] = (b[:at] + f": {n}".encode() + b[at:]).decode()
        for p, c in need:
            if c not in known:
                imports.add((p, c))
                taken.add(c)
    if imports:
        at = 0
        for i, n in enumerate(ast.parse(src).body):        # after the first group of imports
            if not isinstance(n, (ast.Import, ast.ImportFrom)):
                if i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
                    at = n.end_lineno
                    continue
                break
            at = n.end_lineno
        lines[at:at] = [f"from {p} import {c}" for p, c in sorted(imports)]
    return "\n".join(lines)
