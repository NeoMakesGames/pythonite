"""Compiles Python statements and whole functions to Java."""
from __future__ import annotations

import ast
import re

from . import names as N
from .errors import CompileError, suggest
from .exprs import (COLLECTION, Ctx, ENTITY, FUTURE, Holder, MAP, PY, RANK, RESULT, RT, TUPLE, VEC3, VEC3I, Var, guard, located)
from .index import (BOOL, DOUBLE, FINAL, INT, LIST, NULL, OBJECT, PRIVATE, PROTECTED, PUBLIC, SET, STATIC, UNKNOWN, VOID, Method, T, box,
                    cls, erase, java, show, simple, unbox)
from .program import (E, Func, Program, TASK, camel, erase_var, ident, listing, q, returns_value, strip, widen_local, wrap, zero)
from .scope import analyse, assigned_names, completes, has_await

THROWABLE = cls("java/lang/Throwable")


class Body(Ctx):
    """The statements of one function (or lambda, comprehension or top-level line)."""

    none = None

    def __init__(self, prog, mod, func, params, parent=None, probing=False):
        super().__init__(prog, mod, parent)
        self.fn = func
        if func is not None:
            if parent is None:
                self.func, self.uses = func, func.uses
            else:      # `self` still means the method around a nested function
                self.func = parent.func
        self.params = params
        self.probing = probing or self.probing
        self.lines, self.depth, self.scope = [], 0, None
        self.var_types: dict = {}       # name, or (name, line) for a variable that lives in one block
        self.fixed: set = set()
        self.returns: list = []
        self.func_ret: T | None = None
        self.loops: list = []
        self.caught: list = []
        self.is_async = self.is_comp = self.dirty = False
        self.top_level = False
        self.final = True

    def emit(self, text, node=None):
        self.lines.append((self.depth, text, getattr(node, "lineno", None)))

    def open(self, text, node=None):
        self.emit(text, node)
        self.depth += 1

    def close(self, text="}"):
        self.leave()
        self.emit(text)

    def reopen(self, text, node=None):
        self.leave()
        self.open(text, node)

    def leave(self):
        """Ends a Java block: variables declared in it are gone."""
        self.depth -= 1
        self.vars = {k: v for k, v in self.vars.items() if getattr(v, "depth", 0) <= self.depth}

    # ------------------------------------------------------------------ whole functions

    def compile(self):
        f, node = self.fn, self.fn.node
        self.is_async = f.is_async
        self.scope = analyse(node.body, [p[0] for p in self.params], f.is_async)
        if node.returns is not None:
            self.func_ret = self.prog.ann(node.returns, self.mod)
        elif f.override is not None and not f.is_async:
            self.func_ret = erase_var(f.override.ret, f.override)

        def start():
            for name, t, _ in self.params:
                i, j = self.scope.vars.get(name), ident(name)
                if i and i.cell:
                    self.pro.append(f"final {PY}.Ref<{java(t, True)}> {j}_r = new {PY}.Ref<>({j});")
                    j += "_r"
                self.vars[name] = Var(name, t, j, bool(i and i.cell))
        self.fixpoint(node, start)
        if f.ret is None:
            r = self.func_ret if self.func_ret is not None else self.result_type()
            f.ret = cls(TASK, box(r) if r != VOID else OBJECT) if f.is_async else r
        lines = [(0, p, node.lineno) for p in self.pro] + self.lines
        return guard(lines) if self.throws and f.name != "__init__" else lines

    def compile_nested(self, node):
        self.is_async = isinstance(node, ast.AsyncFunctionDef)
        if node.returns is not None and self.func_ret is None:
            self.func_ret = self.prog.ann(node.returns, self.mod)
        base = dict(self.vars)
        self.fixpoint(node, lambda: self.vars.update({k: Var(v.name, v.type, v.jname, v.cell, v.fn) for k, v in base.items()}))
        return self.lines

    def fixpoint(self, node, start):
        """Runs until the types of all local variables settle, then once more for real."""
        uses = len(self.uses)
        for attempt in range(8):
            self.final = attempt > 0 and not self.dirty or attempt == 7
            self.dirty = False
            self.lines, self.pro, self.returns, self.loops, self.caught = [], [], [], [], []
            self.narrow, self.vars, self.throws, self.depth = {}, {}, False, 0
            del self.uses[uses:]
            errs = len(self.prog.errors)
            start()
            for name, i in self.scope.vars.items():      # shared by several blocks: declared at the top
                if i.hoist and not i.is_param and name in self.var_types:
                    v = self.make_var(name, self.var_types[name], name)
                    self.pro.append(self.declaration(v))
            self.run_body(node)
            if self.final and not self.dirty:
                return
            if attempt < 7:
                del self.prog.errors[errs:]

    def run_body(self, node):
        body = node.body
        init = self.fn.name == "__init__" and self.fn.owner is not None and self.parent is None
        if init:
            body = self.constructor_start(body)
        if self.is_async:
            return self.async_body(node, body)
        self.stmts(body)
        if init or not completes(body):
            return
        ret = self.func_ret
        if ret is None:
            if any(t != VOID for t in self.returns):
                self.returns.append(NULL)
                self.emit("return null;")
        elif ret != VOID:
            self.emit(f"return {self.none_code(ret, self.none, None) if ret.kind != 'prim' or self.none else self.must_return(node, ret)};")

    def must_return(self, node, ret):
        e = CompileError(f"`{node.name}` can end without returning a value", node, f"it must always return {show(ret)}")
        e.end_col = e.col + 4
        if self.final and not self.probing:
            self.prog.report(e, self.mod)
        return zero(ret)

    def result_type(self) -> T:
        if all(r == VOID for r in self.returns):
            return VOID
        t = UNKNOWN
        for r in self.returns:
            t = self.join(t, NULL if r == VOID else r, self.fn.node)
        return OBJECT if t == NULL else widen_local(t)

    def constructor_start(self, body):
        c = self.fn.owner
        sup, si = c.info.super, self.ix.get(c.info.super.name)
        cs = si.methods.get("<init>", []) if si else []
        k = next((i for i, s in enumerate(body) if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute) and s.value.func.attr == "__init__"), None)
        if k is None:
            if sup != OBJECT and all(m.params for m in cs):
                raise CompileError("__init__ must call super().__init__(...)", self.fn.node, "it is:\n" + listing(cs))
            return body
        for s in body[:k]:
            self.safe(s)
        call = body[k].value
        try:
            m, args, _ = self.bind(cs, call.args, {x.arg: x.value for x in call.keywords}, call, "super().__init__")
            if not m.flags & (PUBLIC | PROTECTED):
                self.check_access(m, None, call)
            self.emit(f"super({', '.join(args)});", body[k])
        except CompileError as e:
            if self.final and not self.probing:
                self.prog.report(e, self.mod, call)
        return body[k + 1:]

    def stmts(self, body):
        saved = dict(self.narrow)
        for s in body:
            self.safe(s)
            self.learn(s)
            if not completes([s]):
                break
        self.narrow = saved

    def learn(self, s):
        """What is known about types after a statement: after an assert, or an if that leaves."""
        if isinstance(s, ast.If) and not s.orelse and not completes(s.body):
            self.narrow.update(self.checks(s.test, False))
        elif isinstance(s, ast.Assert):
            self.narrow.update(self.checks(s.test, True))

    def safe(self, s):
        """Compiles one statement; an error is kept, so one build shows all of them."""
        try:
            self.stmt(s)
        except CompileError as e:
            if self.final and not self.probing:
                self.prog.report(e, self.mod, s)

    def stmt(self, s):
        m = getattr(self, "s_" + type(s).__name__, None)
        if m is None:
            raise CompileError(f"`{type(s).__name__.lower()}` is not supported in mods", s)
        m(s)

    # ------------------------------------------------------------------ variables

    def settle(self, key, t: T, node) -> T:
        """Adds what a variable is given to what we know about its type."""
        old = self.var_types.get(key)
        if key in self.fixed:
            return old
        new = widen_local(t) if old is None else self.join(old, widen_local(t), node)
        if new != old:
            self.var_types[key] = new
            self.dirty = True
        return new

    def key(self, name, node):
        i = self.scope.vars.get(name) if self.scope else None
        return name if i and (i.hoist or i.is_param) else (name, getattr(node, "lineno", 0))

    def make_var(self, name, t: T, key=None) -> Var:
        i, j, c = self.scope.vars.get(name) if self.scope else None, ident(name), self.parent
        while c:                        # a Java lambda can't reuse an outer variable's name
            if any(v.jname.startswith(j) for v in c.vars.values()):
                j = self.fresh(j)
                break
            c = c.parent
        self.vars[name] = v = Var(name, t, j, bool(i and i.cell))
        v.key = key
        v.depth = 0 if i and i.hoist else self.depth
        return v

    def declaration(self, v: Var, value=None):
        value = value or zero(v.type)
        return f"final {PY}.Ref<{java(v.type, True)}> {v.jname} = new {PY}.Ref<>({value});" if v.cell else f"{java(v.type)} {v.jname} = {value};"

    def set_name(self, name, e: E, node, ann: T | None = None):
        if self.scope and name in self.scope.globals or self.top_level and name in self.mod.globals:
            return self.set_global(name, e, node)
        if name in self.mod.is_mod:
            raise CompileError(f"`{name}` can't be changed", node)
        if e.kind == "value" and e.type == VOID:
            raise CompileError("this call returns nothing, so there is nothing to store", node)
        v, i = self.vars.get(name), self.scope.vars.get(name) if self.scope else None
        if v is None and i is None:
            v = self.lookup(name)
            if v is None:
                raise CompileError(f"`{name}` is not defined", node)
        key = self.key(name, node)
        if ann is not None:
            self.fixed.add(key)
            if self.var_types.get(key) != ann:
                self.var_types[key], self.dirty = ann, True
        empty = lambda t: t.name in (LIST, SET, MAP) and any(a.kind == "unknown" for a in t.args)
        if ann is None and e.kind == "value" and empty(e.type) and empty(self.var_types.get(key, e.type)) and (v is None or self.vars.get(name) is v):
            e = E(e.code, self.settle(key, self.guess(name, e.type, node), node))
            if isinstance(getattr(node, "value", None), ast.AST) and not empty(e.type):
                e = self.expr(node.value, e.type)
        if v is not None and not v.fn:
            if self.vars.get(name) is v and getattr(v, "key", None) is not None and e.kind == "value":
                v.type = self.settle(v.key, e.type, node)
            self.forget(name)
            self.emit(f"{v.jname}{'.v' if v.cell else ''} = {self.coerce(e, v.type, node, f'`{name}`')};", node)
            return
        if e.kind == "func" and ann is None:
            if e.data[0] == "lambda" and e.data[1].args.args:
                raise CompileError("a lambda in a variable needs a type hint", node, f"{name}: Callable[[int], int] = lambda ... (or use def)")
            self.vars[name] = Var(name, UNKNOWN, "", fn=e.data)
            return
        t = ann
        if t is None:
            t = e.type
            t = self.settle(key, t, node)
            if any(a.kind == "unknown" for a in e.type.args) and isinstance(getattr(node, "value", None), ast.AST):
                e = self.expr(node.value, t)
        if t == NULL and self.final:
            raise CompileError(f"`{name}` is only ever None", node, f"add a type hint: {name}: Player | None = None")
        v = self.make_var(name, t, key)
        code = self.coerce(e, t, node, f"`{name}`")
        if i and i.hoist:
            self.pro.append(self.declaration(v))
            self.emit(f"{v.jname}{'.v' if v.cell else ''} = {code};", node)
        elif ann is None and not v.cell and e.type == t and t.kind == "class" and not (i and i.writes > 1):
            self.emit(f"var {v.jname} = {code};", node)
        else:
            self.emit(self.declaration(v, code), node)

    def guess(self, name, t, node):
        """x = []: look at what is put into it later."""
        inner = Ctx(self.prog, self.mod, self)
        names_ = {k if isinstance(k, str) else k[0]: vt for k, vt in self.var_types.items()}
        inner.vars = {k: Var(k, vt, k) for k, vt in names_.items() if k not in self.vars}
        inner.vars[name] = Var(name, t, name)

        def result(n, want):
            e = inner.value(n.value)
            r = self.ix.as_super(e.type, TASK)
            return E("", unbox(r.args[0]) if r and r.args else UNKNOWN)
        inner.x_Await = result
        known = lambda r: not any(a.kind in ("unknown", "null") for a in r.args)
        for x in (x for s in self.fn.node.body for x in ast.walk(s)) if self.fn else ():
            try:
                if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and getattr(x.func.value, "id", "") == name and x.func.attr in ("append", "add", "insert") and x.args:
                    r = T("class", t.name, (box(widen_local(inner.value(x.args[-1]).type)),))
                    if known(r):
                        return r
                if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Subscript) and getattr(x.targets[0].value, "id", "") == name and t.name == MAP:
                    kt = box(widen_local(inner.value(x.targets[0].slice).type))
                    inner.vars[name].type = cls(MAP, kt, UNKNOWN)
                    r = cls(MAP, kt, box(widen_local(inner.value(x.value).type)))
                    if known(r):
                        return r
            except CompileError:
                self.dirty = self.dirty or not self.final
        if self.final and not self.dirty:
            raise CompileError(f"what will `{name}` contain?", node, f"add a type hint: {name}: {'dict[str, int]' if t.name == MAP else 'set[str]' if t.name == SET else 'list[str]'} = ...")
        return t

    def set_global(self, name, e, node):
        g = self.mod.globals.get(name)
        if g is None:
            raise CompileError(f"`{name}` is not a variable of this file", node, f"add `{name} = ...` at the top of the file")
        self.prog.decls.ensure_global(g)
        if g.e is not None:
            raise CompileError(f"`{name}` can't be changed", node)
        self.uses.append(((g.module.name, g.jname), node))
        self.emit(f"\x03{g.module.name}:{g.jname}\x04 = {self.coerce(e, g.type, node, f'`{name}`')};", node)

    def walrus(self, name, e, n) -> Var:
        t = self.settle(name, e.type, n)
        v = self.vars.get(name)
        if v is None:
            v = self.make_var(name, t, name)
            self.pro.append(self.declaration(v))
        return v

    # ------------------------------------------------------------------ assignment

    def s_Assign(self, s):
        t = s.targets[0]
        if len(s.targets) == 1 and isinstance(t, (ast.Tuple, ast.List)):
            v = s.value
            if isinstance(v, (ast.Tuple, ast.List)) and len(v.elts) == len(t.elts):
                es = [self.keep(self.value(x), s) for x in v.elts]     # a, b = b, a
                for x, e in zip(t.elts, es):
                    self.store(x, e, s)
                return
            return self.store(t, self.value(v), s)
        e = self.expr(s.value, self.target_type(t) if len(s.targets) == 1 else None)
        if e.kind not in ("value", "func"):
            e = self.value(s.value)
        if len(s.targets) > 1:
            e = self.keep(e, s)
        for t in s.targets:
            self.store(t, e, s)

    def keep(self, e: E, s, always=True) -> E:
        """Puts a value in a temporary variable so it is evaluated once."""
        if e.const is not None or e.type == NULL or not always and e.simple:
            return e
        x = self.fresh("v")
        self.emit(f"{'var' if e.type.kind == 'class' else java(e.type)} {x} = {e.code};", s)
        return E(x, e.type, simple=True)

    def target_type(self, t):
        """The type an assignment target already has, to guide things like []."""
        try:
            if isinstance(t, ast.Name):
                if self.scope and t.id in self.scope.globals or self.top_level and t.id in self.mod.globals:
                    self.prog.decls.ensure_global(self.mod.globals[t.id])
                    return self.mod.globals[t.id].type
                v = self.vars.get(t.id) or (self.lookup(t.id) if not self.scope or t.id not in self.scope.vars else None)
                vt = v.type if v and not v.fn else self.var_types.get(self.key(t.id, t))
                return vt if vt and vt.kind == "class" and not any(a.kind == "unknown" for a in vt.args) else None
            if isinstance(t, ast.Attribute):
                o = self.expr(t.value)
                ot = T("class", o.data) if o.kind == "class" else o.type
                r = self.ix.find_field(ot, t.attr) or self.ix.find_field(ot, camel(t.attr)) if ot.kind == "class" else None
                return r[1] if r else None
            if isinstance(t, ast.Subscript):
                ot = self.value(t.value).type
                for n, i in ((LIST, 0), (MAP, 1)):
                    c = self.ix.as_super(ot, n)
                    if c and len(c.args) > i:
                        return c.args[i]
        except CompileError:
            pass
        return None

    def store(self, t, e: E, s):
        if isinstance(t, ast.Name):
            self.set_name(t.id, e, s)
        elif isinstance(t, (ast.Tuple, ast.List)):
            e = self.keep(e, s)
            star = next((i for i, x in enumerate(t.elts) if isinstance(x, ast.Starred)), None)
            if star is not None:
                l = self.ix.as_super(e.type, LIST) if e.type.kind == "class" else None
                if not l:
                    raise CompileError(f"*{getattr(t.elts[star].value, 'id', 'name')} needs a list on the right, not {show(e.type)}", s)
                el, after = unbox(l.args[0]) if l.args else UNKNOWN, len(t.elts) - star - 1
                for i, x in enumerate(t.elts):
                    if i == star:
                        self.store(x.value, E(f"{PY}.slice({e.code}, {star}, {-after if after else 'null'}, 1)", cls(LIST, *l.args)), s)
                    else:
                        self.store(x, E(f"{PY}.get({e.code}, {i if i < star else i - len(t.elts)})", el), s)
                return
            for x, part in zip(t.elts, self.parts(e, len(t.elts), s)):
                self.store(x, part, s)
        elif isinstance(t, ast.Attribute):
            self.set_attr(self.expr(t.value), t.attr, e, t, s)
            if path := self.path(t):
                self.forget(path)
        elif isinstance(t, ast.Subscript):
            self.set_item(self.value(t.value), t, e, s)
        else:
            raise CompileError("can't assign to this", t)

    def set_item(self, o: E, t, e: E, s):
        if isinstance(t.slice, ast.Slice):
            raise CompileError("assigning to a slice is not supported", t)
        i, ty = self.value(t.slice), o.type
        l, m = self.ix.as_super(ty, LIST), self.ix.as_super(ty, MAP)
        if ty.kind == "array":
            self.emit(f"{o.p()}[{self.coerce(i, INT, t.slice, 'the index')}] = {self.coerce(e, ty.args[0], s, 'the value')};", s)
        elif l:
            self.emit(f"{PY}.setItem({o.code}, {self.coerce(i, INT, t.slice, 'the index')}, {self.coerce(e, l.args[0] if l.args else UNKNOWN, s, 'the value')});", s)
        elif m:
            k, v = m.args if m.args else (UNKNOWN, UNKNOWN)
            self.emit(f"{o.p()}.put({self.coerce(i, k, t.slice, 'the key')}, {self.coerce(e, v, s, 'the value')});", s)
        else:
            for nm in ("__setitem__", "set", "put"):
                ms = [x for x in self.ix.find_methods(ty, nm) if len(x.params) == 2 and not x.static] if ty.kind == "class" else []
                if ms:
                    mm, args, ret = self.bind(ms, [Holder(i, t.slice), Holder(e, s)], {}, s, "[ ] =")
                    return self.emit(self.invoke(o, mm, args, s, ret).code + ";", s)
            raise CompileError(f"[ ] = does not work on {show(ty)}", s)

    def set_attr(self, o: E, name, e: E, t, s):
        if o.kind == "class":
            r = self.ix.find_field(T("class", o.data), name)
            if not r or not r[0].static:
                raise CompileError(f"{simple(o.data)} has no `{name}` that can be set", t, suggest(name, self.ix.get(o.data).fields))
            if not self.ix.get(o.data).user:
                self.widen_field(r[0], t, True)
            return self.emit(f"{java(T('class', o.data))}.{name} = {self.coerce(e, r[1], s, f'`{name}`')};", s)
        if o.kind != "value" or o.type.kind != "class":
            raise CompileError(f"can't set `.{name}` on this", t)
        ty, own = o.type, o.code == "this"
        fields = [r for r in (self.ix.find_field(ty, f) for f in dict.fromkeys((name, camel(name)))) if r and not r[0].static]
        ext = [m for m in self.prog.ext.get("set_" + name, []) if len(m.params) == 2 and self.fits(ty, m)]
        c = camel(name)
        setters = [m for m in self.ix.find_methods(ty, "set" + c[:1].upper() + c[1:]) if len(m.params) == 1 and not m.static]
        if own and self.probing and not fields and not ext and not setters:
            ft = widen_local(e.type if e.kind == "value" else UNKNOWN)      # self.x = ... makes a new field
            if ft.kind in ("null", "unknown") or any(a.kind == "unknown" for a in ft.args):
                hint = {LIST: "list[str] = []", MAP: "dict[str, int] = {}", SET: "set[str] = set()"}.get(ft.name, "Player | None = None")
                self.prog.report(CompileError(f"`self.{name}` needs a type hint", s, f"self.{name}: {hint}"), self.mod)
                ft = OBJECT if ft.kind != "class" else ft
            return self.prog.add_field(self.fn.owner, name, ft, None, False, False, s)

        def put(r):
            self.emit(f"{o.p()}.{r[0].name} = {self.coerce(e, r[1], s, f'`{name}`')};", s)
            u = self.user(r[0].owner)
            if u and u.fields.get(name, (0, 0, 0, False))[3] and self.ix.is_sub(T("class", u.jname), N.MC + "world/level/block/entity/BlockEntity"):
                self.emit(f"{o.p()}.setChanged();", s)          # so that it is saved, and players see it
        for r in fields:
            if r[0].flags & (PUBLIC | (PROTECTED if own else 0)) and not (r[0].flags & FINAL and (ext or setters)):
                if r[0].flags & FINAL:
                    self.widen_field(r[0], t, True)
                return put(r)
        if ext:
            return self.emit(self.call_ext(o, ext, [Holder(e, s)], {}, s, name).code + ";", s)
        if setters:
            m, args, ret = self.bind(setters, [Holder(e, s)], {}, s, name)
            return self.emit(self.invoke(o, m, args, s, ret).code + ";", s)
        if fields:
            self.widen_field(fields[0][0], t, True)
            return put(fields[0])
        if self.ix.get(ty.name).user:
            raise CompileError(f"{show(ty)} has no field `{name}`", t, suggest(name, self.ix.get(ty.name).fields) or f"add `{name}: <type>` to the class")
        self.attr(o, name, t)
        raise CompileError(f"`{name}` can be read but not set", t)

    def parts(self, e: E, k, n):
        """The pieces of a value being unpacked into k names."""
        t = e.type
        if t.kind == "array":
            return [E(f"{e.code}[{i}]", t.args[0]) for i in range(k)]
        if t.name.startswith(TUPLE):
            if int(t.name[-1]) != k:
                raise CompileError(f"this has {t.name[-1]} values, but there are {k} names", n)
            return [E(f"{e.code}.{'abcde'[i]}()", unbox(t.args[i]) if t.args else UNKNOWN) for i in range(k)]
        if t.kind == "class":
            en, l = self.ix.as_super(t, "java/util/Map$Entry"), self.ix.as_super(t, LIST)
            if en and k == 2:
                return [E(f"{e.code}.{g}()", unbox(a)) for g, a in zip(("getKey", "getValue"), en.args or (UNKNOWN, UNKNOWN))]
            if k == 3 and (t.name == VEC3 or self.ix.is_sub(t, VEC3I)):
                return [E(f"{e.code}.{a}()", DOUBLE if t.name == VEC3 else INT) for a in (("x", "y", "z") if t.name == VEC3 else ("getX", "getY", "getZ"))]
            if l:
                return [E(f"{PY}.get({e.code}, {i})", unbox(l.args[0]) if l.args else UNKNOWN) for i in range(k)]
        raise CompileError(f"can't unpack {show(t)} into {k} names", n)

    def s_AnnAssign(self, s):
        t = self.prog.ann(s.annotation, self.mod)
        if not isinstance(s.target, ast.Name):
            if s.value is not None:
                self.store(s.target, self.expr(s.value, t), s)
        elif s.value is None:
            key = self.key(s.target.id, s)
            self.fixed.add(key)
            self.var_types[key] = t
            if s.target.id not in self.vars:
                self.emit(self.declaration(self.make_var(s.target.id, t, key)), s)
        else:
            self.set_name(s.target.id, self.expr(s.value, t), s, t)

    def s_AugAssign(self, s):
        op, t = type(s.op).__name__, s.target
        if isinstance(t, ast.Name):
            cur = self.value(located(ast.Name(t.id, ast.Load()), t))
            return self.set_name(t.id, self.binop(op, cur, self.value(s.value), s), s)
        if isinstance(t, ast.Attribute):
            o = self.expr(t.value)
            if o.kind == "value":
                o = self.keep(o, s, False)
            cur = self.attr(o, t.attr, t)
            self.set_attr(o, t.attr, self.binop(op, cur, self.value(s.value), s), t, s)
            if path := self.path(t):
                self.forget(path)
            return
        if isinstance(t, ast.Subscript) and not isinstance(t.slice, ast.Slice):
            o, i = self.keep(self.value(t.value), s, False), self.keep(self.value(t.slice), s, False)
            t2 = located(ast.Subscript(Holder(o, t.value), Holder(i, t.slice), ast.Load()), t)
            return self.set_item(o, t2, self.binop(op, self.value(t2), self.value(s.value), s), s)
        raise CompileError("can't do this", s)

    # ------------------------------------------------------------------ simple statements

    def s_Expr(self, s):
        if isinstance(s.value, ast.Constant):
            return
        if isinstance(s.value, ast.Await):
            raise CompileError("`await` only works inside `async def`", s, "write `async def` instead of `def`")
        e = self.expr(s.value)
        if e.kind in ("func", "builtin"):
            raise CompileError("this function is not called", s, "add ()")
        if e.kind == "decl" and e.data is None:
            return          # a recipe: it only makes files
        if e.kind != "value":
            raise CompileError("this line does nothing", s)
        self.emit(self.statement(e, s.value) + ";", s)

    def s_Pass(self, s):
        pass

    s_Global = s_Nonlocal = s_Pass

    def s_Import(self, s):
        self.prog.decls.do_import(self.mod, s)

    s_ImportFrom = s_Import

    def s_Return(self, s):
        v, ret = s.value, self.func_ret
        if isinstance(v, ast.Constant) and v.value is None and (ret is None or ret == VOID or ret.name == RESULT or self.none):
            v = None
        if self.is_async:
            if v is None:
                self.returns.append(VOID)
                self.emit("task_.finish(null);", s)
            else:
                e = self.value(v, ret)
                self.returns.append(widen_local(e.type))
                self.emit(f"task_.finish({self.coerce(e, box(ret), s, 'the result') if ret not in (None, VOID) else e.code});", s)
            self.emit("return;", s)
            return
        if self.fn is None:
            raise CompileError("`return` only works inside a function", s)
        if v is None:
            self.returns.append(VOID)
            if ret is None and returns_value(self.fn.node):
                self.emit("return null;", s)
            elif ret is None or ret == VOID:
                self.emit("return;", s)
            else:
                self.emit(f"return {self.none_code(ret, self.none, s)};", s)
            return
        if self.fn.name == "__init__":
            raise CompileError("__init__ can't return a value", s)
        if ret == VOID:
            raise CompileError("this function can't return a value", s, "the game does not expect one here, or the hint says -> None")
        e = self.expr(v, ret)
        if e.kind != "value" and not (e.kind == "func" and ret is not None):
            e = self.value(v)
        if ret is not None:
            self.returns.append(ret)
            self.emit(f"return {self.coerce(e, ret, s, 'the result')};", s)
            return
        if e.type == VOID:
            raise CompileError("this call returns nothing", s)
        self.returns.append(widen_local(e.type))
        self.emit(f"return {e.code};", s)

    def s_Raise(self, s):
        if s.exc is None:
            if not self.caught:
                raise CompileError("`raise` alone only works inside `except`", s)
            return self.emit(f"throw {PY}.sneaky({self.caught[-1]});", s)
        e = self.expr(s.exc)
        if e.kind in ("builtin", "class"):
            e = self.expr(located(ast.Call(s.exc, [], []), s.exc))
        if e.kind != "value" or not self.ix.is_sub(e.type, THROWABLE.name):
            raise CompileError("only exceptions can be raised", s, 'raise ValueError("what went wrong")')
        self.emit(f"throw {PY}.sneaky({e.code});", s)

    def s_Assert(self, s):
        msg = f"{PY}.str({self.value(s.msg).code})" if s.msg is not None else q("assert failed: " + (ast.get_source_segment(self.mod.src, s.test) or ""))
        self.emit(f"{PY}.check({self.cond(s.test)}, {msg});", s)

    def s_Delete(self, s):
        for t in s.targets:
            if not isinstance(t, ast.Subscript):
                raise CompileError("del works on list and dict items", s)
            self.emit(f"{PY}.delItem({self.value(t.value).code}, {self.value(t.slice).code});", s)

    # ------------------------------------------------------------------ blocks

    def test(self, node) -> str:
        """A condition. While types are still being worked out, a bad one must not hide its block."""
        try:
            return strip(self.cond(node))
        except CompileError:
            if self.final:
                raise
            return "false"

    def s_If(self, s):
        saved, first = dict(self.narrow), True
        while True:
            c = self.test(s.test)
            (self.open if first else self.reopen)(f"{'' if first else '} else '}if ({c}) {{", s)
            first, before = False, dict(self.narrow)
            self.narrow.update(self.checks(s.test, True))
            self.stmts(s.body)
            self.narrow = {**before, **self.checks(s.test, False)}
            if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If):
                s = s.orelse[0]
                continue
            break
        if s.orelse:
            self.reopen("} else {")
            self.stmts(s.orelse)
        self.narrow = saved
        self.close()

    def loop(self, s, head):
        """Shared by while and for: narrowing, break flags and `else`."""
        flag = None
        if s.orelse:
            flag = self.fresh("done")
            self.emit(f"boolean {flag} = true;", s)
        saved = dict(self.narrow)
        for x in ast.walk(s):
            if isinstance(x, (ast.Name, ast.Attribute)) and isinstance(x.ctx, ast.Store) and (path := self.path(x) or getattr(x, "id", None)):
                self.forget(path)
        head()
        self.loops.append(("java", flag))
        self.stmts(s.body)
        self.loops.pop()
        self.narrow = saved
        self.close()
        if s.orelse:
            self.open(f"if ({flag}) {{")
            self.stmts(s.orelse)
            self.close()

    def s_While(self, s):
        def head():
            always = isinstance(s.test, ast.Constant) and bool(s.test.value)
            self.open(f"while ({'true' if always else self.test(s.test)}) {{", s)
            self.narrow.update(self.checks(s.test, True))
        self.loop(s, head)

    def s_For(self, s):
        self.loop(s, lambda: self.open_for(s.target, s.iter, s))

    def open_for(self, target, it, s):
        """Opens a Java for loop and gives the target its value."""
        if isinstance(it, ast.Call) and getattr(it.func, "id", "") == "range" and isinstance(target, ast.Name) and 1 <= len(it.args) <= 3 and not it.keywords and not self.lookup("range"):
            a = [self.coerce(self.value(x), INT, x, "range()") for x in it.args]
            start, stop, step = ("0", a[0], "1") if len(a) == 1 else (a[0], a[1], a[2] if len(a) == 3 else "1")
            i = self.fresh("i")

            def fixed(x):
                if re.fullmatch(r"-?\d+", x):
                    return x
                n = self.fresh("n")
                self.emit(f"final int {n} = {x};", s)
                return n
            stop, step = fixed(stop), fixed(step)
            if step == "0":
                raise CompileError("range() step must not be zero", s)
            num = re.fullmatch(r"-?\d+", step)
            test = f"{i} {'<' if int(step) > 0 else '>'} {stop}" if num else f"{step} > 0 ? {i} < {stop} : {i} > {stop}"
            self.open(f"for (int {i} = {start}; {test}; {i + '++' if step == '1' else f'{i} += {step}'}) {{", s)
            return self.bind_target(target, E(i, INT, simple=True), s)
        code, el = self.iterate(it)
        x = self.fresh("x")
        self.open(f"for (var {x} : {code}) {{", s)
        self.bind_target(target, E(x, unbox(el), simple=True), s)

    def bind_target(self, target, e, s):
        if self.is_comp:
            if isinstance(target, ast.Name):
                j = self.fresh(ident(target.id))
                self.vars[target.id] = Var(target.id, e.type, j)
                return self.emit(f"{java(e.type) if e.type.kind == 'prim' else 'var'} {j} = {e.code};", s)
            for t, p in zip(target.elts, self.parts(e, len(target.elts), target)):
                self.bind_target(t, p, s)
            return
        self.store(target, e, s)

    def s_Break(self, s, what="break"):
        if not self.loops:
            raise CompileError(f"`{what}` only works inside a loop", s)
        kind, d = self.loops[-1]
        if kind == "async":
            self.emit(f"{d[1]}.call();" if what == "break" else f"{d[0]}.next();", s)
            self.emit("return;", s)
            return
        if d and what == "break":
            self.emit(f"{d} = false;", s)
        self.emit(f"{what};", s)

    def s_Continue(self, s):
        self.s_Break(s, "continue")

    def s_With(self, s):
        heads = []
        for i in s.items:
            e = self.value(i.context_expr)
            if not self.ix.is_sub(e.type, "java/lang/AutoCloseable"):
                raise CompileError(f"{show(e.type)} can't be used with `with`", i.context_expr)
            x = self.fresh("w")
            heads.append((f"var {x} = {e.code}", i.optional_vars, E(x, e.type, simple=True)))
        self.throws = True
        self.open(f"try ({'; '.join(h[0] for h in heads)}) {{", s)
        for _, t, e in heads:
            if t is not None:
                self.store(t, e, s)
        self.stmts(s.body)
        self.close()

    def s_Try(self, s):
        flag = None
        if s.orelse:
            flag = self.fresh("ok")
            self.emit(f"boolean {flag} = false;", s)
        self.open("try {", s)
        self.stmts(s.body)
        if flag and completes(s.body):
            self.emit(f"{flag} = true;")
        if s.handlers:
            x = self.fresh("e")
            self.reopen(f"}} catch (Throwable {x}) {{", s.handlers[0])
            self.caught.append(x)
            everything = False
            for k, h in enumerate(s.handlers):
                if everything:
                    raise CompileError("this can never run, because an earlier `except` catches everything", h)
                ts = [THROWABLE] if h.type is None else [self.exc_type(t) for t in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])]
                everything = THROWABLE in ts
                test = "" if everything else f"if ({' || '.join(f'{x} instanceof {java(t)}' for t in ts)}) "
                self.open(f"{'else ' if k else ''}{test}{{", h)
                if h.name:
                    t = ts[0] if len(ts) == 1 else THROWABLE
                    self.bind_final(h.name, f"({java(t)}) {x}", t, h)
                self.stmts(h.body)
                self.close()
            if not everything:
                self.emit(f"else throw {PY}.sneaky({x});")
            self.caught.pop()
        if s.finalbody:
            self.reopen("} finally {")
            self.stmts(s.finalbody)
        self.close()
        if s.orelse:
            self.open(f"if ({flag}) {{")
            self.stmts(s.orelse)
            self.close()

    def bind_final(self, name, code, t, node):
        v = self.vars[name] = Var(name, t, self.fresh(ident(name)))
        v.depth = self.depth
        self.emit(f"{java(t)} {v.jname} = {code};", node)

    def exc_type(self, n) -> T:
        if isinstance(n, ast.Name) and n.id in N.EXCEPTIONS and n.id not in self.mod.names and n.id not in self.mod.classes:
            return cls(N.EXCEPTIONS[n.id])
        t = self.prog.ann(n, self.mod)
        if not self.ix.is_sub(t, THROWABLE.name):
            raise CompileError(f"{show(t)} is not an exception", n)
        return t

    def s_Match(self, s):
        subj = self.keep(self.value(s.subject), s)
        lab = self.fresh("match")
        self.open(f"{lab}: {{", s)
        for c in s.cases:
            binds = []
            test = self.pattern(c.pattern, subj, binds)
            self.open(f"if ({test}) {{" if test else "{", c.pattern)
            for name, e in binds:
                self.bind_final(name, e.code, e.type, c.pattern)
            if c.guard is not None:
                self.open(f"if ({strip(self.cond(c.guard))}) {{", c.guard)
            self.stmts(c.body)
            if completes(c.body):
                self.emit(f"break {lab};")
            if c.guard is not None:
                self.close()
            self.close()
            if not test and c.guard is None:
                break
        self.close()

    def pattern(self, p, subj: E, binds):
        """A Java test for a case, or None when it always matches."""
        if isinstance(p, ast.MatchValue):
            return strip(self.compare("Eq", subj, self.value(p.value, subj.type), p, p.value, p))
        if isinstance(p, ast.MatchSingleton):
            return f"{subj.code} == null" if p.value is None else ("" if p.value else "!") + self.truth(subj, p)
        if isinstance(p, ast.MatchOr):
            cs = [self.pattern(x, subj, binds) for x in p.patterns]
            return None if None in cs else " || ".join(cs)
        if isinstance(p, ast.MatchAs):
            c = self.pattern(p.pattern, subj, binds) if p.pattern is not None else None
            if p.name:
                t = self.prog.ann(p.pattern.cls, self.mod) if isinstance(p.pattern, ast.MatchClass) else None
                binds.append((p.name, E(f"({java(t)}) {subj.code}", t) if t else subj))
            return c
        if isinstance(p, ast.MatchClass) and not p.patterns and not p.kwd_patterns:
            return f"{subj.code} instanceof {java(box(self.prog.ann(p.cls, self.mod)))}"
        raise CompileError("this pattern is not supported", p, "use values, `Type()`, `Type() as name`, `a | b` or `_`")

    def s_FunctionDef(self, s):
        if s.decorator_list:
            raise CompileError("decorators only work on functions at the top of the file", s)
        args = s.args.args
        hinted = isinstance(s, ast.FunctionDef) and all(a.annotation is not None for a in args) and len(args) <= 4 and not s.args.defaults
        e = E("", UNKNOWN, "func", ("nested", s, self))
        if not hinted:
            self.vars[s.name] = Var(s.name, UNKNOWN, "", fn=e.data)
            return
        ps = [box(self.prog.ann(a.annotation, self.mod)) for a in args]
        r = self.prog.ann(s.returns, self.mod) if s.returns is not None else T("var", "R") if returns_value(s) else VOID
        code, rt = self.function_code(e, Method("call", PUBLIC, "", tuple(ps), box(r) if r != VOID else VOID), s)
        r = rt if r.kind == "var" else r
        t = cls(f"{RT}Fn$A{len(ps)}", *ps) if r == VOID else cls(f"{RT}Fn$F{len(ps)}", *ps, box(r))
        v = self.vars[s.name] = Var(s.name, t, self.fresh(ident(s.name)))
        self.emit(f"final {java(t)} {v.jname} = {code};", s)

    s_AsyncFunctionDef = s_FunctionDef

    def s_ClassDef(self, s):
        raise CompileError("classes must be at the top of the file, not inside a function", s)

    # ------------------------------------------------------------------ async
    # Everything after an await becomes a callback that Task runs on the game thread.

    def async_body(self, node, body):
        params = [p[0] for p in self.params] if self.params else [a.arg for a in node.args.args]
        owner = next((v.jname + (".v" if v.cell else "") for v in (self.vars.get(p) for p in params) if v and v.type.kind == "class" and self.ix.is_sub(v.type, ENTITY)), "null")
        rt = self.func_ret if self.func_ret not in (None, VOID) else OBJECT
        self.emit(f"final var task_ = new pythonite.rt.Task<{java(rt, True)}>({owner});", node)
        self.open("task_.step(() -> {", node)
        self.steps(body, lambda: self.emit("task_.finish(null);"))
        self.close("});")
        if self.parent is None:
            self.emit("return task_;")

    def steps(self, body, tail):
        for i, s in enumerate(body):
            if not has_await(s):
                self.safe(s)
                self.learn(s)
                if not completes([s]):
                    return
                continue
            try:
                self.step(s, lambda: self.steps(body[i + 1:], tail))
            except CompileError as e:
                if self.final and not self.probing:
                    self.prog.report(e, self.mod, s)
            return
        tail()

    def awaited(self, node, at, then):
        """task_.await(value, result -> { then(result) });"""
        e = self.value(node)
        t = self.ix.as_super(e.type, TASK) or self.ix.as_super(e.type, FUTURE)
        if not t:
            raise CompileError(f"can't await {show(e.type)}", at, "await works on async functions, @python functions, sleep() and background()")
        r = self.fresh("r")
        self.open(f"task_.await({e.code}, {r} -> {{", at)
        then(Holder(E(r, unbox(t.args[0]) if t.args else OBJECT, simple=True), at))
        self.close("});")

    def lift(self, node, then):
        """Runs each await inside node first, then calls then(node with the results put in)."""
        order = []

        def find(n, blocked):
            inner = blocked or isinstance(n, (ast.BoolOp, ast.IfExp, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp))
            for c in ast.iter_child_nodes(n):
                if not isinstance(c, (ast.Lambda, ast.stmt)):
                    find(c, inner)
            if isinstance(n, ast.Await):
                if blocked:
                    raise CompileError("`await` can't be used inside and/or, if-else or a comprehension", n, "await it on its own line first")
                order.append(n)
        find(node, False)

        def step(k, repl):
            if k == len(order):
                return then(Replace(repl).visit(clone(node)))
            self.awaited(Replace(repl).visit(clone(order[k].value)), order[k], lambda r: step(k + 1, {**repl, id(order[k]): r}))
        step(0, {})

    def step(self, s, rest):
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Await):
            return self.lift(s.value.value, lambda v: self.awaited(v, s, lambda r: rest()))
        if isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Return, ast.Expr, ast.Assert)):
            def done(v):
                self.stmt(v)
                if completes([v]):
                    rest()
            return self.lift(s, done)
        if not isinstance(s, (ast.If, ast.While, ast.For)):
            raise CompileError("`await` can't be used inside this block yet", s, "move the code with await into its own async function, and await that")
        after = self.fresh("after")
        saved = dict(self.narrow)
        self.open(f"final pythonite.rt.Fn.A0 {after} = () -> {{", s)
        rest()
        self.close("};")
        self.narrow = saved
        if isinstance(s, ast.If):
            def branch(test):
                self.open(f"if ({self.test(test)}) {{", s)
                self.narrow = {**saved, **self.checks(test, True)}
                self.steps(s.body, lambda: self.emit(f"{after}.call();"))
                self.narrow = {**saved, **self.checks(test, False)}
                self.reopen("} else {")
                self.steps(s.orelse, lambda: self.emit(f"{after}.call();"))
                self.narrow = saved
                self.close()
            return self.lift(s.test, branch)
        if s.orelse:
            raise CompileError("`else` on a loop with await is not supported", s)
        loop, it = self.fresh("loop"), self.fresh("it")
        self.emit(f"final var {loop} = new pythonite.rt.Task.Loop();", s)

        def body():
            self.loops.append(("async", (loop, after)))
            self.steps(s.body, lambda: self.emit(f"{loop}.next();"))
            self.loops.pop()
        if isinstance(s, ast.For):
            if has_await(s.iter):
                raise CompileError("await the list on its own line before the loop", s.iter)
            code, el = self.iterate(s.iter)
            self.emit(f"final var {it} = {PY}.toList({code}).iterator();", s)
            self.open(f"{loop}.body = () -> {{", s)
            self.emit(f"if (!{it}.hasNext()) {{ {after}.call(); return; }}", s)
            self.store(s.target, E(f"{it}.next()", unbox(el)), s)
            body()
        else:
            self.open(f"{loop}.body = () -> {{", s)
            def test(t):
                if not (isinstance(t, ast.Constant) and t.value):
                    self.emit(f"if (!({self.test(t)})) {{ {after}.call(); return; }}", s)
                body()
            self.lift(s.test, test)
        self.close("};")
        self.emit(f"{loop}.next();", s)


def clone(n):
    """A copy of a syntax tree whose nodes remember where they came from."""
    if isinstance(n, Holder) or not isinstance(n, ast.AST):
        return n
    c = type(n).__new__(type(n))
    for f, v in ast.iter_fields(n):
        setattr(c, f, [clone(x) for x in v] if isinstance(v, list) else clone(v))
    c.origin = getattr(n, "origin", id(n))
    return located(c, n)


class Replace(ast.NodeTransformer):
    def __init__(self, repl):
        self.repl = repl

    def visit(self, n):
        r = self.repl.get(getattr(n, "origin", None))
        return r if r is not None else self.generic_visit(n)


Program.Body = Body
