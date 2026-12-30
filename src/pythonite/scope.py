"""Works out where a function's variables live before any code is written.

Python variables belong to the whole function; Java variables belong to a block and may only be
used in lambdas when they never change. For each name we decide: declare it where it is first
assigned, hoist it to the top of the function, and/or keep it in a Ref cell.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field

FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


@dataclass
class Info:
    first: tuple | None = None
    hoist: bool = False
    captured: bool = False
    writes: int = 0
    seen: list = field(default_factory=list)
    is_param: bool = False

    @property
    def cell(self):
        return self.captured and (self.writes + self.is_param > 1 or self.hoist)


def assigned_names(target):
    for n in ast.walk(target):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            yield n.id


class Scope(ast.NodeVisitor):
    def __init__(self, params=(), force_cells=False):
        self.vars: dict[str, Info] = {}
        self.globals: set[str] = set()
        self.nonlocals: set[str] = set()
        self.path: tuple = ()
        self.counter = 0
        self.depth = 0          # >0 while inside a nested function
        self.shadow: list[set] = []
        self.force = force_cells
        for p in params:
            self.vars[p] = Info(first=(), is_param=True)

    def finish(self):
        for n in self.globals | self.nonlocals:
            self.vars.pop(n, None)
        for i in self.vars.values():
            if i.writes == 0 and not i.is_param:
                i.first = None
        self.vars = {n: i for n, i in self.vars.items() if i.is_param or i.first is not None}
        for i in self.vars.values():
            if i.is_param:
                continue
            # Each write outside the current region starts a new one; a read outside means one shared variable.
            region = None
            for path, kind in i.seen:
                if region is None or path[:len(region)] != region:
                    if kind == "r":
                        i.hoist = True
                        break
                    region = path
            if self.force:
                i.hoist = i.captured = True
        if self.force:
            for i in self.vars.values():
                if i.is_param and i.writes:
                    i.captured = True
        return self

    def block(self, body):
        old = self.path
        self.counter += 1
        self.path = old + (self.counter,)
        for s in body:
            self.visit(s)
        self.path = old

    def write(self, name, path=None):
        if self.depth:
            if any(name in s for s in self.shadow):
                return
            i = self.vars.setdefault(name, Info())
            i.captured = True
            i.writes += 1
            i.seen.append((self.path, "w"))
            return
        i = self.vars.setdefault(name, Info())
        i.writes += 1
        p = self.path if path is None else path
        if i.first is None:
            i.first = p
        i.seen.append((p, "w"))

    def read(self, name):
        if any(name in s for s in self.shadow):
            return
        i = self.vars.setdefault(name, Info())
        i.seen.append((self.path, "r"))
        if self.depth:
            i.captured = True

    # -- statements that make Java blocks
    def visit_If(self, n):
        self.visit(n.test)
        self.block(n.body)
        self.block(n.orelse)

    def visit_While(self, n):
        self.visit(n.test)
        self.loop(n.body)
        self.block(n.orelse)

    def loop(self, body, targets=()):
        old = self.path
        self.counter += 1
        self.path = old + (self.counter,)
        for t in targets:
            self.write(t)
        for s in body:
            self.visit(s)
        self.path = old

    def visit_For(self, n):
        self.visit(n.iter)
        self.loop(n.body, list(assigned_names(n.target)))
        self.block(n.orelse)

    visit_AsyncFor = visit_For

    def visit_Try(self, n):
        self.block(n.body)
        for h in n.handlers:
            old = self.path
            self.counter += 1
            self.path = old + (self.counter,)
            if h.name:
                self.write(h.name)
            for s in h.body:
                self.visit(s)
            self.path = old
        self.block(n.orelse)
        self.block(n.finalbody)

    def visit_With(self, n):
        old = self.path
        for i in n.items:
            self.visit(i.context_expr)
        self.counter += 1
        self.path = old + (self.counter,)
        for i in n.items:
            if i.optional_vars is not None:
                for t in assigned_names(i.optional_vars):
                    self.write(t)
        for s in n.body:
            self.visit(s)
        self.path = old

    def visit_Match(self, n):
        self.visit(n.subject)
        for c in n.cases:
            old = self.path
            self.counter += 1
            self.path = old + (self.counter,)
            for p in ast.walk(c.pattern):
                if isinstance(p, (ast.MatchAs, ast.MatchStar)) and p.name:
                    self.write(p.name)
                elif isinstance(p, ast.expr):
                    self.visit(p)
            if c.guard:
                self.visit(c.guard)
            for s in c.body:
                self.visit(s)
            self.path = old

    # -- assignments
    def visit_Assign(self, n):
        self.visit(n.value)
        for t in n.targets:
            self.visit(t)

    def visit_AnnAssign(self, n):
        if n.value:
            self.visit(n.value)
        self.visit(n.target)

    def visit_AugAssign(self, n):
        if isinstance(n.target, ast.Name):
            self.read(n.target.id)
        self.visit(n.value)
        self.visit(n.target)

    def visit_NamedExpr(self, n):
        self.visit(n.value)
        name = n.target.id
        self.write(name, ())
        if not self.depth:
            self.vars[name].hoist = True

    def visit_Name(self, n):
        if isinstance(n.ctx, ast.Load):
            self.read(n.id)
        else:
            self.write(n.id)

    def visit_Global(self, n):
        if not self.depth:
            self.globals.update(n.names)
        else:
            self.shadow[-1].update(n.names)

    def visit_Nonlocal(self, n):
        if not self.depth:
            self.nonlocals.update(n.names)

    # -- nested functions
    def nested(self, args, body):
        own = {a.arg for a in args}
        inner = Scope(own)
        for s in body:
            inner.visit(s)
        local = {k for k, i in inner.vars.items() if i.writes or i.is_param} - inner.nonlocals
        self.shadow.append(local)
        self.depth += 1
        for s in body:
            self.visit(s)
        self.depth -= 1
        self.shadow.pop()

    def visit_FunctionDef(self, n):
        for d in n.args.defaults:
            self.visit(d)
        self.write(n.name)
        self.nested(n.args.args, n.body)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, n):
        self.nested(n.args.args, [n.body])

    def comp(self, n):
        own = set()
        for g in n.generators:
            own |= set(assigned_names(g.target))
        self.depth += 1
        self.visit(n.generators[0].iter)        # in Java, all of it can end up inside a lambda
        self.shadow.append(own)
        for i, g in enumerate(n.generators):
            if i:
                self.visit(g.iter)
            for c in g.ifs:
                self.visit(c)
        for f in ("elt", "key", "value"):
            if getattr(n, f, None) is not None:
                self.visit(getattr(n, f))
        self.depth -= 1
        self.shadow.pop()

    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = comp

    def visit_ClassDef(self, n):
        pass


def analyse(body, params=(), force_cells=False) -> Scope:
    s = Scope(params, force_cells)
    for x in body:
        s.visit(x)
    return s.finish()


def has_await(node) -> bool:
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Await):
            return True
        if isinstance(n, FUNCS) and n is not node:
            continue
        stack.extend(ast.iter_child_nodes(n))
    return False


def completes(body) -> bool:
    """Can control reach the end of these statements?"""
    for s in body:
        if isinstance(s, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
            return False
        if isinstance(s, ast.If) and s.orelse and not completes(s.body) and not completes(s.orelse):
            return False
        if isinstance(s, ast.While) and isinstance(s.test, ast.Constant) and s.test.value and not has_break(s.body):
            return False
        if isinstance(s, ast.With) and not completes(s.body):
            return False
        if isinstance(s, ast.Try):
            if s.finalbody and not completes(s.finalbody):
                return False
            if not completes(s.body + s.orelse) and all(not completes(h.body) for h in s.handlers):
                return False
        if isinstance(s, ast.Match) and any(isinstance(c.pattern, ast.MatchAs) and c.pattern.pattern is None and not c.guard for c in s.cases) and all(not completes(c.body) for c in s.cases):
            return False
    return True


def has_break(body) -> bool:
    for s in body:
        if isinstance(s, ast.Break):
            return True
        if isinstance(s, (ast.For, ast.While)):
            if has_break(s.orelse):
                return True
            continue
        for f in ("body", "orelse", "finalbody"):
            if has_break(getattr(s, f, None) or []):
                return True
        for h in getattr(s, "handlers", []) + getattr(s, "cases", []):
            if has_break(h.body):
                return True
    return False
