"""`if MINECRAFT >= "26.4":` is decided while building, so code for other versions is left out completely."""
from __future__ import annotations

import ast
import re

from .errors import CompileError
from .versions import compare, line, number

NAME = "MINECRAFT"
OPS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}
SWAP = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "==", "!=": "!="}
LEAVES = (ast.Return, ast.Raise, ast.Continue, ast.Break)


def known(n) -> bool:
    """Is this True or False because of the Minecraft version?"""
    return getattr(n, "decided", False)


def decide(tree: ast.Module, mc: str, patches=False) -> ast.Module:
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "pythonite":
            names |= {a.asname or NAME for a in n.names if a.name in (NAME, "*")}
            n.names = [a for a in n.names if a.name != NAME] or [ast.copy_location(ast.alias("Mod", "_"), n)]
    return Decide(names, mc, patches).visit(tree) if names else tree


class Decide(ast.NodeTransformer):
    def __init__(self, names, mc, patches):
        self.names, self.mc, self.patches = names, mc, patches

    def is_mc(self, n):
        return isinstance(n, ast.Name) and n.id in self.names

    def answer(self, value, node):
        c = ast.copy_location(ast.Constant(value), node)
        c.decided = True
        return c

    # -- expressions
    def visit_Name(self, n):
        if self.is_mc(n):
            if not isinstance(n.ctx, ast.Load):
                raise CompileError(f"`{n.id}` is the Minecraft version and can't be changed", n)
            return ast.copy_location(ast.Constant(self.mc), n)
        return n

    def version(self, n) -> str:
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"\d+(\.\d+)+", n.value):
            if self.patches and len(number(n.value)) > 2 and line(n.value) == line(self.mc):
                raise CompileError(f"this jar is for every {self.mc}, so it can't be decided here whether that is {n.value}", n, f"ask for \"{self.mc}\", or choose single versions in pythonite.toml, such as \"{self.mc}.1\"")
            return n.value
        hint = f"write the version in quotes: \"{n.value}\"" if isinstance(n, ast.Constant) and isinstance(n.value, float) else "for example: if MINECRAFT >= \"26.4\":"
        raise CompileError("MINECRAFT can only be compared with a version", n, hint)

    def visit_Compare(self, n):
        sides = [n.left, *n.comparators]
        if not any(map(self.is_mc, sides)):
            return self.generic_visit(n)
        ok = True
        for a, op, b in zip(sides, n.ops, sides[1:]):
            if self.is_mc(a) and isinstance(op, (ast.In, ast.NotIn)) and isinstance(b, (ast.Tuple, ast.List, ast.Set)):
                ok &= any(compare(self.mc, "==", self.version(x)) for x in b.elts) == isinstance(op, ast.In)
            elif type(op) not in OPS:
                raise CompileError("MINECRAFT can be compared with <, <=, >, >=, ==, != and in", n)
            elif self.is_mc(a):
                ok &= compare(self.mc, OPS[type(op)], self.version(b))
            elif self.is_mc(b):
                ok &= compare(self.mc, SWAP[OPS[type(op)]], self.version(a))
            else:
                raise CompileError("compare MINECRAFT on its own, and join the parts with `and`", n)
        return self.answer(ok, n)

    def visit_BoolOp(self, n):
        stop = isinstance(n.op, ast.Or)        # `or` ends at the first True, `and` at the first False
        out = []
        for v in n.values:
            v = self.visit(v)
            if known(v):
                if v.value == stop:
                    return self.answer(stop, n) if not out else self.join(n, [*out, v])
            else:
                out.append(v)
        return self.join(n, out) if out else self.answer(not stop, n)

    def join(self, n, values):
        n.values = values
        return n if len(values) > 1 else values[0]

    def visit_UnaryOp(self, n):
        n.operand = self.visit(n.operand)
        return self.answer(not n.operand.value, n) if isinstance(n.op, ast.Not) and known(n.operand) else n

    def visit_IfExp(self, n):
        n.test = self.visit(n.test)
        if known(n.test):
            return self.visit(n.body if n.test.value else n.orelse)
        n.body, n.orelse = self.visit(n.body), self.visit(n.orelse)
        return n

    # -- statements
    def visit_FunctionDef(self, n):
        if any(isinstance(d, ast.Name) and d.id == "python" for d in n.decorator_list):
            hit = next((x for x in ast.walk(n) if self.is_mc(x)), None)
            if hit:
                raise CompileError("MINECRAFT can't be used inside a @python function, because it runs outside the game", hit, "give it to the function as an argument")
        return self.generic_visit(n)

    def block(self, body) -> list:
        out = []
        for s in body:
            if isinstance(s, ast.If):
                s.test = self.visit(s.test)
                if known(s.test):
                    part = self.block(s.body if s.test.value else s.orelse)
                    out += part
                    if part and isinstance(part[-1], LEAVES):
                        break           # what follows is for the other versions
                    continue
                s.body, s.orelse = self.block(s.body) or [self.nothing(s)], self.block(s.orelse)
            else:
                s = self.visit(s)
            out.append(s)
        return out

    def nothing(self, at):
        return ast.copy_location(ast.Pass(), at)

    def generic_visit(self, n):
        for k, v in ast.iter_fields(n):
            if isinstance(v, list) and v and isinstance(v[0], ast.stmt):
                v[:] = self.block(v) or ([self.nothing(v[0])] if k == "body" and not isinstance(n, ast.Module) else [])
            elif isinstance(v, list):
                v[:] = [self.visit(x) if isinstance(x, ast.AST) else x for x in v]
            elif isinstance(v, ast.AST):
                setattr(n, k, self.visit(v))
        return n
