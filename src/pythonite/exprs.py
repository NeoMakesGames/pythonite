"""Compiles Python expressions to Java expressions."""
from __future__ import annotations

import ast
import keyword
import re
from dataclasses import replace

from . import names as N
from .errors import CompileError, suggest
from .index import (ABSTRACT, BOOL, CHAR, DOUBLE, ENUM, FINAL, FLOAT, INT, LIST, LONG, MAP, NULL, OBJECT, PROTECTED, PUBLIC, SET, STRING,
                    UNKNOWN, VOID, Field, Method, T, box, cls, descriptor, erase, java, show, simple, subst, unbox)
from .program import (E, Func, Global, Program, TASK, UMethod, camel, erase_var, has_vars, ident, inline, is_call, listing, own_nodes, q,
                      sig, strip, widen_local, wrap)
from .scope import analyse, assigned_names

RT, MC = N.RT, N.MC
PY = "pythonite.rt.Py"
VEC3, BLOCKPOS, VEC3I = MC + "world/phys/Vec3", MC + "core/BlockPos", MC + "core/Vec3i"
COMPONENT, IDENT, RESULT = MC + "network/chat/Component", MC + "resources/Identifier", MC + "world/InteractionResult"
ITEMSTACK, ITEMLIKE, ITEM = MC + "world/item/ItemStack", MC + "world/level/ItemLike", MC + "world/item/Item"
BLOCK, STATE = MC + "world/level/block/Block", MC + "world/level/block/state/BlockState"
HOLDER, SOUND, ENTITYTYPE, ENTITY = MC + "core/Holder", MC + "sounds/SoundEvent", MC + "world/entity/EntityType", MC + "world/entity/Entity"
EFFECT, ATTRIBUTE = MC + "world/effect/MobEffect", MC + "world/entity/ai/attributes/Attribute"
MUTABLE = cls(MC + "network/chat/MutableComponent")
FUTURE, ITERABLE, COLLECTION = "java/util/concurrent/CompletableFuture", "java/lang/Iterable", "java/util/Collection"
CLASS = "java/lang/Class"
PARTICLE = MC + "core/particles/ParticleOptions"
RANK = {n: i for i, n in enumerate(("byte", "short", "char", "int", "long", "float", "double"))}
WHOLE = ("byte", "short", "int", "long")
TUPLE = RT + "Py$T"
SYMBOLS = {"Add": "+", "Sub": "-", "Mult": "*", "Div": "/", "Mod": "%", "BitAnd": "&", "BitOr": "|", "BitXor": "^", "LShift": "<<",
           "RShift": ">>", "FloorDiv": "//", "Pow": "**", "MatMult": "@"}
FROM_TEXT = {COMPONENT: "text", IDENT: "id", ITEM: "item", ITEMLIKE: "item", BLOCK: "block", STATE: "state", ITEMSTACK: "stack",
             ENTITYTYPE: "entity", SOUND: "sound", MC + "core/particles/ParticleOptions": "particle"}


def num_max(*ts):
    return max(ts, key=lambda t: RANK[t.name])


class Var:
    def __init__(self, name, type, jname, cell=False, fn=None):
        self.name, self.type, self.jname, self.cell, self.fn = name, type, jname, cell, fn


class Holder(ast.expr):
    """An argument that is already compiled."""
    _fields = ()

    def __init__(self, e: E, at=None):
        super().__init__()
        self.e = e
        for a in ("lineno", "col_offset", "end_lineno", "end_col_offset"):
            setattr(self, a, getattr(at, a, None))


class NoMatch(CompileError):
    pass


def located(new, at):
    return ast.copy_location(new, at)


class Ctx:
    def __init__(self, prog: Program, mod, parent: "Ctx | None" = None):
        self.prog, self.mod, self.parent, self.ix = prog, mod, parent, prog.index
        self.vars: dict[str, Var] = {}
        self.narrow: dict = {}
        self.throws = False
        self.pro: list = []            # declarations placed at the start of the enclosing Java body
        self.func: Func | None = parent.func if parent else None
        self.uses = parent.uses if parent else []
        self.probing = parent.probing if parent else False
        self.root = parent.root if parent else self
        self.tmp = 0

    # ------------------------------------------------------------------ names

    def fresh(self, base="t"):
        self.root.tmp += 1
        return f"{base}_{self.root.tmp}"

    def touch(self, cname: str, node):
        """Remembers that client-only code is used here."""
        if cname == RT + "EasyClient":
            x = n.func if isinstance(n := node, ast.Call) else n
            self.uses.append((("client", f"{getattr(x, 'attr', getattr(x, 'id', 'this'))}, which only exists in the player's own game"), node))
        elif cname.startswith(N.CLIENT):
            self.uses.append((("client", cname), node))

    def lookup(self, name) -> Var | None:
        c = self
        while c:
            if name in c.vars:
                return c.vars[name]
            c = c.parent
        return None

    def narrowed(self, name):
        c = self
        while c:
            if name in c.narrow:
                return c.narrow[name]
            if name.partition(".")[0] in c.vars:
                return None
            c = c.parent
        return None

    def path(self, node) -> str | None:
        """`hit.entity` for a variable, or an attribute of one: what isinstance() can tell something about."""
        names_ = []
        while isinstance(node, ast.Attribute):
            names_.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            return None
        v = self.lookup(node.id)
        if v and v.fn or not v and not (names_ and self.this and self.func.node.args.args and node.id == self.func.node.args.args[0].arg):
            return None
        return ".".join([node.id, *reversed(names_)])

    def forget(self, path: str):
        """After a new value, what was known about it and its attributes no longer holds."""
        for k in [k for k in self.narrow if k == path or k.startswith(path + ".")]:
            del self.narrow[k]

    @property
    def this(self):
        return self.func.owner if self.func and not self.func.static else None

    def user(self, name):
        i = self.ix.get(name)
        if i and i.user:
            self.prog.prepare_class(i.user)
            if self.func:
                self.prog.decls.ensure_class(i.user)
            return i.user
        return None

    # ------------------------------------------------------------------ conversions

    def cost(self, e: E, t: T, bounds=None):
        """How well an expression fits a type (0 is exact); None when it does not."""
        if e.kind == "func":
            m = self.ix.functional(t)
            if m is None:
                return None
            n = self.arity(e)
            return 1 if n is None or n[0] <= len(m.params) <= n[1] else 4 if n[0] < len(m.params) else None
        if t.kind == "var":
            b = (bounds or {}).get(t.name, OBJECT)
            if e.kind == "class":
                u = self.user(e.data)
                return self.cost(u.value, t, bounds) if u and u.value else None
            if e.kind != "value" or e.type == VOID:
                return None
            if b == OBJECT or b.kind == "var" or e.type.kind in ("null", "unknown"):
                return 2
            if e.type.kind == "prim":
                return 2 if self.ix.is_sub(box(e.type), b.name) else None
            c = self.cost(e, erase(b))
            return None if c is None else c + 1
        if e.kind == "class":
            if t.name == CLASS:
                return 1
            u = self.user(e.data)
            return self.cost(u.value, t, bounds) if u and u.value else None
        s = e.type
        if e.kind != "value" or s == VOID:
            return None
        if t.kind == "unknown" or s.kind == "unknown":
            return 5
        if s == NULL:
            return None if t.kind == "prim" else 1
        if t.kind == "prim":
            s2 = unbox(s)
            if s2.kind != "prim":
                return None
            if s2 == t:
                return 0 if s.kind == "prim" else 1
            if not (s2.is_num and t.is_num):
                return None
            if CHAR in (s2, t):
                return 4 if s2 == INT or t in (INT, LONG) else None
            if RANK[s2.name] < RANK[t.name]:
                return 1 if t.name in ("long", "double") else 1.5
            if s2 == DOUBLE:
                return 1 if t == FLOAT else None
            if s2 == FLOAT:
                return None
            return 4 if s2 != LONG else 5
        if t == OBJECT:
            return 4
        if s.kind == "prim":
            bx = box(s)
            if t.name == bx.name:
                return 1
            if self.ix.is_sub(bx, t.name):
                return 3
            if s.is_num and t.name in ("java/lang/Double", "java/lang/Float", "java/lang/Long") and not (s in (DOUBLE, FLOAT) and t.name.endswith("Long")):
                return 3
            return 5 if s == BOOL and t.name == RESULT else None
        if t.kind == "array":
            if s.kind == "array":
                return 0 if s == t else 2 if "prim" not in (s.args[0].kind, t.args[0].kind) else None
            return 5 if self.ix.is_sub(s, COLLECTION) else None
        if s.kind == "array":
            return None
        if s.kind == "var":
            return 3
        if s.name == t.name:
            return 0
        if self.ix.is_sub(s, t.name):
            return 1 + 0.1 * next(i for i, x in enumerate(self.ix.walk(s)) if x.name == t.name)
        r = self.implicit(e, t)
        return r[1] if r else None

    def implicit(self, e: E, t: T):
        """(Java code, cost) of a friendly conversion, such as "hi" to a chat Component."""
        s = e.type
        def conv(f, c=6):
            return f"pythonite.rt.Conv.{f}({e.code})", c
        arg = t.args[0].name if t.args and t.args[0].kind == "class" else ""
        if s == STRING:
            tag = isinstance(e.const, str) and e.const.startswith("#")
            if t.name == MC + "tags/TagKey" and tag:
                reg = {ITEM: "ITEM", BLOCK: "BLOCK", ENTITYTYPE: "ENTITY_TYPE", EFFECT: "MOB_EFFECT"}.get(arg)
                return (f"pythonite.rt.Mods.tag(net.minecraft.core.registries.Registries.{reg}, {q(e.const[1:] if ':' in e.const else 'minecraft:' + e.const[1:])})", 5) if reg else None
            if tag and t.name in (BLOCK, ITEM, STATE, ITEMLIKE, ITEMSTACK, ENTITYTYPE):
                return None
            if t.name in FROM_TEXT:
                return conv(FROM_TEXT[t.name])
            if t.name == HOLDER:
                f = {EFFECT: "effect", ATTRIBUTE: "attribute", SOUND: "soundHolder"}.get(arg)
                return conv(f) if f else None
            info = self.ix.get(t.name)
            if info and isinstance(e.const, str):
                k = e.const.upper().replace(" ", "_")
                if k in info.fields and info.fields[k].static and info.fields[k].type.name == t.name:
                    return f"{java(erase(t))}.{k}", 6
                if t.name == "java/lang/Character" and len(e.const) == 1:
                    return f"{q(e.const)}.charAt(0)", 6
            return None
        if t.name == ITEMSTACK and self.ix.is_sub(s, ITEMLIKE):
            return conv("stack")
        if t.name == STATE and self.ix.is_sub(s, BLOCK):
            return conv("state")
        if t.name == BLOCK and s.name == STATE:
            return conv("block")
        if t.name in (ITEM, ITEMLIKE) and s.name == ITEMSTACK:
            return f"{e.p()}.getItem()", 6
        if t.name == ITEM and self.ix.is_sub(s, ITEMLIKE):
            return f"{e.p()}.asItem()", 6
        if t.name == VEC3 and (self.ix.is_sub(s, VEC3I) or s.name == TUPLE + "3"):
            return conv("vec")
        if t.name == BLOCKPOS and s.name in (VEC3, TUPLE + "3"):
            return conv("pos")
        if t.name in (VEC3, BLOCKPOS) and self.ix.is_sub(s, ENTITY):
            return f"{e.p()}.{'position' if t.name == VEC3 else 'blockPosition'}()", 7
        if t.name == HOLDER and arg and self.ix.is_sub(s, arg):
            f = {EFFECT: "effect", BLOCK: "holder", ITEM: "holder", SOUND: "soundHolder"}.get(arg)
            return conv(f) if f else None
        h = self.ix.as_super(s, HOLDER)
        if h and h.args and h.args[0].kind == "class" and self.ix.is_sub(h.args[0], t.name):
            return f"{e.p()}.value()", 6
        return None

    def maker(self, e: E, t: T) -> E:
        """A class given where a function is expected means its constructor."""
        if e.kind != "class" or t.kind != "class" or t.name in (CLASS, "java/lang/Object") or not self.ix.functional(t):
            return e
        u = self.user(e.data)
        if u and u.value and self.cost(u.value, t) is not None:
            return e
        return E("", UNKNOWN, "func", ("ctor", e.data))

    def coerce(self, e: E, t: T, node, what="this") -> str:
        """Java code for e as a value of type t."""
        e = self.maker(e, t)
        if e.kind == "func":
            m = self.ix.functional(t)
            if m is None:
                self.mismatch(e, t, node, what)
            return self.function_code(e, m, node)[0]
        if e.type == STRING and e.const is not None and t.kind == "class":
            e = self.named(e, t, node) or e
        if self.cost(e, t) is None:
            self.mismatch(e, t, node, what)
        if e.kind == "class":
            return java(erase(T("class", e.data))) + ".class" if t.name == CLASS else self.coerce(self.user(e.data).value, t, node, what)
        s = e.type
        if t.kind in ("unknown", "var") or t == OBJECT or s == NULL:
            return e.code
        if s.kind == "unknown":
            return f"(({java(t, True)}) (Object) {e.p()})"
        if t.kind == "prim":
            s2 = unbox(s)
            if s2 == t or not t.is_num:
                return e.code
            if isinstance(e.const, (int, float)) and not isinstance(e.const, bool):
                if t in (DOUBLE, FLOAT):
                    return f"{float(e.const)!r}{'f' if t == FLOAT else ''}"
                if t == LONG:
                    return f"{e.const}L"
            if s2 == LONG and t == INT:
                return f"Math.toIntExact({e.code})"
            return f"({t.name}) {e.p()}" if s.kind == "prim" else f"({t.name}) ({s2.name}) {e.p()}"      # Java can't turn a Double into a float at once
        if s.kind == "prim":
            if t.name == RESULT:
                return f"({e.code} ? {java(t)}.SUCCESS : {java(t)}.PASS)"
            if t.name != box(s).name and t.name in ("java/lang/Double", "java/lang/Float", "java/lang/Long"):
                c = self.coerce(e, unbox(t), node)
                return c if e.const is not None else f"({java(unbox(t))}) {E(c, s).p()}"
            return e.code
        if t.kind == "array" and s.kind == "class":
            el = t.args[0]
            if el.kind == "prim":
                f = {"int": "mapToInt(x_ -> ((Number) x_).intValue())", "double": "mapToDouble(x_ -> ((Number) x_).doubleValue())", "long": "mapToLong(x_ -> ((Number) x_).longValue())"}.get(el.name)
                if not f:
                    self.mismatch(e, t, node, what)
                return f"{e.p()}.stream().{f}.toArray()"
            return f"{e.p()}.toArray(new {java(erase(el))}[0])"
        if s.kind in ("array", "var") or self.ix.is_sub(s, t.name):
            return e.code
        return self.implicit(e, t)[0]

    def mismatch(self, e, t, node, what):
        got = show(e.type) if e.kind == "value" else f"the class {simple(str(e.data))}" if e.kind == "class" else "a function"
        s, u, hint = unbox(e.type), unbox(t), None
        info = self.ix.get(t.name) if t.kind == "class" else None
        if s in (DOUBLE, FLOAT) and u.kind == "prim" and u.name in WHOLE:
            hint = "use int(...) to drop the decimals, or round(...)"
        elif t == STRING:
            hint = 'use str(...) or an f-string: f"{value}"'
        elif t.kind == "prim" and e.type == NULL:
            hint = f"write `{show(t)} | None` as the type if it may be missing"
        elif e.type == STRING and info and info.flags & ENUM and e.const is not None:
            vals = [k.lower() for k, f in info.fields.items() if f.static and f.type.name == t.name]
            hint = "use one of: " + ", ".join(vals[:24])
        elif t.kind == s.kind == "class" and self.ix.is_sub(t, s.name):
            hint = f"check it first: `if isinstance(x, {simple(t.name)}):`"
        raise CompileError(f"{what} should be {show(t)}, but it is {got}", node, hint)

    def join(self, a: T, b: T, n) -> T:
        """A type that fits both."""
        if a == b or b.kind == "unknown":
            return a
        if a.kind == "unknown":
            return b
        if NULL in (a, b):
            return box(b if a == NULL else a)
        ua, ub = unbox(a), unbox(b)
        if ua.is_num and ub.is_num:
            r = widen_local(num_max(ua, ub))
            return box(r) if "class" in (a.kind, b.kind) else r
        if ua == ub:
            return box(ua)
        if a.kind == b.kind == "class":
            if a.name == b.name:
                return b if any(x.kind == "unknown" for x in a.args) else a
            if self.ix.is_sub(a, b.name):
                return b
            for x in self.ix.walk(a):
                if x != OBJECT and self.ix.is_sub(b, x.name) and (x is a or not self.ix.get(x.name).interface):
                    return x
        raise CompileError(f"this is {show(a)} in one place and {show(b)} in another", n, "use one type, or give the variable a type hint with a shared parent type")

    # ------------------------------------------------------------------ conditions

    def truth(self, e: E, node) -> str:
        if e.kind != "value" or e.type == VOID:
            raise CompileError("this can't be used as a condition", node, "add ()" if e.kind == "func" else "it returns nothing" if e.type == VOID else None)
        t = e.type
        if t == NULL:
            return "false"
        if t == BOOL:
            return e.code
        if unbox(t) == BOOL:
            return f"Boolean.TRUE.equals({e.code})"
        if t.kind == "class" and t not in (STRING, OBJECT) and t.name != ITEMSTACK and not t.name.startswith("java/") and not self.ix.is_sub(t, COLLECTION) and not self.ix.is_sub(t, MAP):
            return f"({e.code} != null)"
        return f"{PY}.truthy({e.code})"

    def cond(self, node) -> str:
        """A condition. isinstance checks are remembered for the later parts of an `and`."""
        if isinstance(node, ast.BoolOp):
            both = isinstance(node.op, ast.And)
            out, saved = [], dict(self.narrow)
            for v in node.values:
                out.append(self.cond(v))
                self.narrow.update(self.checks(v, both))
            self.narrow = saved
            return "(" + (" && " if both else " || ").join(out) + ")"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return f"!{wrap(self.cond(node.operand))}"
        return self.truth(self.expr(node), node)

    def checks(self, node, yes: bool) -> dict:
        """What a condition tells about variable types when it is true (or false)."""
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return self.checks(node.operand, not yes)
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And) == yes:
            return {k: t for v in node.values for k, t in self.checks(v, yes).items()}
        if yes and isinstance(node, ast.Call) and getattr(node.func, "id", "") == "isinstance" and len(node.args) == 2 and not isinstance(node.args[1], ast.Tuple):
            if path := self.path(node.args[0]):
                return {path: box(self.prog.ann(node.args[1], self.mod))}
        return {}

    # ------------------------------------------------------------------ simple expressions

    def expr(self, node, want: T | None = None) -> E:
        m = getattr(self, "x_" + type(node).__name__, None)
        if m is None:
            raise CompileError(f"`{type(node).__name__}` is not supported in mods", node)
        try:
            e = m(node, want)
            if e.type.kind == "class":
                self.user(e.type.name)      # a class of another file may not have its parents and methods yet
            return e
        except CompileError as e:
            raise e.at(node)

    def value(self, node, want=None) -> E:
        """An expression that must produce a value."""
        e = self.expr(node, want)
        if e.kind == "class":
            u = self.user(e.data)
            if u and u.value:
                return u.value
            return E(java(T("class", e.data)) + ".class", cls(CLASS, T("class", e.data)), simple=True)
        if e.kind in ("func", "builtin"):
            raise CompileError("a function can't be used here", node, "call it with (), or pass it where a function is expected")
        if e.kind != "value":
            raise CompileError("this can't be used as a value", node)
        if e.type == VOID:
            raise CompileError("this call returns nothing", node)
        return e

    def x_Holder(self, n, want):
        return n.e

    def x_Constant(self, n, want):
        v = n.value
        if v is None:
            return E("null", NULL, simple=True)
        if isinstance(v, bool):
            return E(str(v).lower(), BOOL, const=v, simple=True)
        if isinstance(v, int):
            if want is not None and unbox(want) == LONG:
                return E(f"{v}L", LONG, const=v, simple=True)
            if 0x7FFFFFFF < v <= 0xFFFFFFFF and (ast.get_source_segment(self.mod.src, n) or "").lower().startswith("0x"):
                return E(f"0x{v:08X}", INT, simple=True)       # a colour such as 0xFFFF0000
            return E(str(v), INT, const=v, simple=True) if abs(v) <= 0x7FFFFFFF else E(f"{v}L", LONG, const=v, simple=True)
        if isinstance(v, float):
            return E(repr(v) if abs(v) != float("inf") else "Double.POSITIVE_INFINITY", DOUBLE, const=v, simple=True)
        if isinstance(v, str):
            return E(q(v), STRING, const=v, simple=True)
        raise CompileError("this kind of value is not supported", n)

    def x_JoinedStr(self, n, want):
        parts = []
        for v in n.values:
            if isinstance(v, ast.Constant):
                parts.append(q(v.value))
                continue
            e = self.value(v.value)
            if v.format_spec is not None:
                if any(not isinstance(x, ast.Constant) for x in v.format_spec.values):
                    raise CompileError("the format after `:` must be fixed text", v)
                parts.append(f"{PY}.fmt({e.code}, {q(''.join(x.value for x in v.format_spec.values))})")
            else:
                parts.append(f"{PY}.{'repr' if v.conversion == 114 else 'str'}({e.code})")
        if len(parts) == 1:
            return E(parts[0], STRING)
        return E("(" + " + ".join(parts) + ")", STRING) if parts else E('""', STRING, const="")

    def x_Name(self, n, want):
        v = self.lookup(n.id)
        if v:
            if v.fn:
                return E("", UNKNOWN, "func", v.fn)
            code = v.jname + (".v" if v.cell else "")
            nt = self.narrowed(n.id)
            if nt is not None and nt.name != v.type.name:
                return E(f"(({java(nt)}) {code})", nt, simple=True)
            return E(code, v.type, simple=True)
        if self.this and self.func.node.args.args and n.id == self.func.node.args.args[0].arg:
            return E("this", T("class", self.this.jname), simple=True)
        return self.global_name(n.id, n)

    def global_name(self, name, n) -> E:
        m = self.mod
        if name in m.globals:
            g = m.globals[name]
            self.prog.decls.ensure_global(g)
            if g.e is not None:
                return g.e
            self.uses.append(((g.module.name, g.jname), n))
            return E(f"\x03{g.module.name}:{g.jname}\x04", g.type, simple=True)
        if name in m.funcs:
            return E("", UNKNOWN, "func", ("user", m.funcs[name]))
        if name in m.classes:
            self.prog.prepare_class(m.classes[name])
            return E("", UNKNOWN, "class", m.classes[name].jname)
        if name in m.is_mod:
            return E("", UNKNOWN, "mod")
        if name in m.names:
            e = m.names[name]
            if e.kind == "class":
                self.touch(e.data, n)
            return self.other(*e.data, n) if e.kind == "from" else e
        if name in N.BUILTINS or name in N.EXCEPTIONS:
            return E("", UNKNOWN, "builtin", name)
        opts, c = [*m.globals, *m.funcs, *m.classes, *m.names], self
        while c:
            opts += list(c.vars)
            c = c.parent
        raise CompileError(f"`{name}` is not defined", n, suggest(name, opts) or self.prog.import_hint(name))

    def other(self, mod2, name, n) -> E:
        """A name from another file of the mod."""
        if not any(name in d for d in (mod2.globals, mod2.funcs, mod2.classes, mod2.names, mod2.is_mod)):
            raise CompileError(f"{mod2.name}.py has no `{name}`", n, suggest(name, [*mod2.globals, *mod2.funcs, *mod2.classes]))
        c = Ctx(self.prog, mod2)
        c.uses = self.uses
        return c.global_name(name, n)

    # ------------------------------------------------------------------ attributes

    def x_Attribute(self, n, want):
        e = self.attr(self.expr(n.value), n.attr, n, want)
        path = self.path(n) if e.kind == "value" else None
        nt = self.narrowed(path) if path else None
        if nt is not None and nt.name != e.type.name:
            return E(f"(({java(nt)}) {e.p()})", nt, simple=True)
        return e

    def attr(self, o: E, name, n, want=None) -> E:
        name = self.plain(name)
        if o.kind == "mod":
            return self.prog.decls.mod_attr(self, name, n)
        if o.kind == "pkg":
            full = f"{o.data}/{name}"
            if o.data in self.prog.modules:
                return self.other(self.prog.modules[o.data], name, n)
            if self.ix.get(full):
                self.touch(full, n)
                return E("", UNKNOWN, "class", full)
            if self.ix.package_exists(full):
                return E("", UNKNOWN, "pkg", full)
            raise CompileError(f"there is no `{name}` in {o.data.replace('/', '.')}", n)
        if o.kind in ("class", "module"):
            return self.static_attr(o, name, n)
        if o.kind == "super":
            raise CompileError("super() can only be used to call methods", n)
        if o.kind == "decl":
            raise CompileError(f"`.{name}` can't be used here", n)
        if o.kind != "value":
            raise CompileError("a function has no attributes", n)
        t = self.receiver(o, name, n)
        if t.kind == "array":
            if name == "length":
                return E(f"{o.p()}.length", INT)
            raise CompileError(f"{show(t)} has no `{name}`", n, "arrays work with len(), [ ] and for loops")
        if t.name.startswith(TUPLE):
            raise CompileError("tuples have no attributes", n, "use t[0], or unpack it: a, b = t")
        names_ = list(dict.fromkeys((name, camel(name))))
        own = o.code == "this"
        cap = camel(name)[:1].upper() + camel(name)[1:]
        for f in names_:
            r = self.ix.find_field(t, f)
            if r and not r[0].static and r[0].flags & (PUBLIC | (PROTECTED if own else 0)):
                fi = self.ix.get(r[0].owner)
                if not fi.user and not r[0].flags & PUBLIC and self.func and camel(self.func.name) != "get" + cap and any(not x.params and not x.static for x in self.ix.find_methods(t, "get" + cap)):
                    continue        # a hidden field with a public getter: the getter gives the useful value
                if fi.user or fi.flags & PUBLIC:
                    return E(f"{o.p()}.{f}", r[1], simple=o.simple)
        g = [m for m in self.prog.ext.get("get_" + name, []) if len(m.params) == 1 and self.fits(t, m)]
        if g:
            return self.call_ext(o, g, [], {}, n, name)
        cap = camel(name)[:1].upper() + camel(name)[1:]
        for c in dict.fromkeys((name, "get" + cap, "is" + cap, "has" + cap, camel(name))):
            for m in self.ix.find_methods(t, c):
                if not m.params and not m.static and m.ret != VOID and m.flags & (PUBLIC | (PROTECTED if own else 0)):
                    if c == name and want is not None and self.ix.functional(want):
                        return E("", UNKNOWN, "func", ("method", o, name))
                    return self.invoke(o, m, [], n)
        for f in names_:
            r = self.ix.find_field(t, f)
            if r and not r[0].static:
                self.widen_field(r[0], n)
                return E(f"{o.p()}.{f}", r[1], simple=o.simple)
        if any(self.ix.find_methods(t, c) for c in names_) or any(self.fits(t, m) for m in self.prog.ext.get(name, [])):
            return E("", UNKNOWN, "func", ("method", o, name))
        self.no_member(t, name, n)

    @staticmethod
    def plain(name):
        """`stack.is_(x)`: Java names that Python reserves are written with a _ after them."""
        return name[:-1] if name.endswith("_") and keyword.iskeyword(name[:-1]) else name

    REGISTRY = {ENTITYTYPE: ("entity", "world/entity/EntityTypes"), ITEM: ("item", "world/item/Items"), ITEMLIKE: ("item", "world/item/Items"),
                BLOCK: ("block", "world/level/block/Blocks"), EFFECT: ("effect", "world/effect/MobEffects")}

    def named(self, e: E, t: T, node) -> E | None:
        """A game id written as text, checked now: "zombie" becomes EntityTypes.ZOMBIE."""
        key = t.args[0].name if t.name == HOLDER and t.args and t.args[0].name == EFFECT else ITEM if t.name == ITEMSTACK else BLOCK if t.name == STATE else t.name
        if key == PARTICLE and e.type == STRING and isinstance(e.const, str):
            return self.named_particle(e.const, node)
        if e.type != STRING or not isinstance(e.const, str) or e.const.startswith("#") or key not in self.REGISTRY:
            return None
        kind, holder = self.REGISTRY[key]
        ns, _, name = e.const.rpartition(":")
        if ns not in ("", "minecraft"):
            return None
        ids = self.ix.ids.get(kind, ())
        if ids and name not in ids:
            raise CompileError(f"there is no {kind} called \"{e.const}\"", node, suggest(name, ids))
        if kind == "entity":
            holder = N.entity_types(self.ix).removeprefix(MC)
        f = self.ix.get(MC + holder)
        f = f.fields.get(name.upper()) if f else None
        return E(f"{java(cls(MC + holder))}.{name.upper()}", f.type, simple=True) if f and f.static else None

    def named_particle(self, text: str, node):
        """Only a particle without options can be written as text, and this is checked now, not in the game."""
        ns, _, name = text.rpartition(":")
        types = self.ix.get(MC + "core/particles/ParticleTypes")
        if ns not in ("", "minecraft") or not types:
            return None
        every = {k.lower(): f.type for k, f in types.fields.items() if f.static}
        if name not in every:
            raise CompileError(f"there is no particle called \"{text}\"", node, suggest(name, every))
        t = every[name]
        if simple(t.name) != "SimpleParticleType":
            kind = simple(t.args[0].name) if t.args and t.args[0].kind == "class" else "ParticleOptions"
            raise CompileError(f"the particle \"{text}\" needs extra options, so its name is not enough", node,
                               f"make a {kind} for ParticleTypes.{name.upper()}, or use a simple particle such as \"flame\"")
        return None

    def receiver(self, o: E, name, n) -> T:
        t = box(o.type)
        if t == NULL or t.kind == "unknown":
            raise CompileError(f"can't tell what type this is, so `.{name}` can't be used", n, "add a type hint where the variable is made, for example `target: Player | None = None`")
        if o.type == VOID:
            raise CompileError("this call returns nothing", n)
        return OBJECT if t.kind == "var" else t

    def no_member(self, t: T, name, n):
        opts = self.ix.member_names(t)
        for m in list(opts):
            if re.match(r"(get|is|has)[A-Z]", m):
                opts.add(re.sub(r"(?<!^)([A-Z])", r"_\1", re.sub(r"^(get|is|has)", "", m)).lower())
        for k, ms in self.prog.ext.items():
            if any(self.fits(t, m) for m in ms):
                opts.add(re.sub(r"^[gs]et_", "", k))
        raise CompileError(f"{show(t)} has no `{name}`", n, suggest(name, opts) or f"run `pythonite show {simple(t.name)}` to see everything it has")

    def fits(self, t: T, m: Method) -> bool:
        """Can this value be the first parameter of an easy helper?"""
        p = m.params[0]
        return p.kind == "var" or p.kind == t.kind == "class" and self.ix.is_sub(t, p.name)

    def static_attr(self, o, name, n) -> E:
        c = T("class", o.data)
        if name in ("class_", "__class__"):
            return E(java(c) + ".class", cls(CLASS, c), simple=True)
        for f in dict.fromkeys((name, camel(name))):
            r = self.ix.find_field(c, f)
            if r and r[0].static:
                if not self.ix.get(r[0].owner).user and not (r[0].flags & PUBLIC and self.ix.get(r[0].owner).flags & PUBLIC):
                    self.widen_field(r[0], n)
                return E(f"{java(c)}.{f}", r[1], simple=True)
        if self.ix.get(f"{o.data}${name}"):
            self.touch(o.data, n)
            self.need_class(f"{o.data}${name}")
            return E("", UNKNOWN, "class", f"{o.data}${name}")
        ms = self.ix.find_methods(c, name) or self.ix.find_methods(c, camel(name))
        u = self.user(o.data)
        if ms and not (u and u.value):
            return E("", UNKNOWN, "func", ("static", o.data, name))
        if u and u.value:
            return self.attr(u.value, name, n)
        info = self.ix.get(o.data)
        opts = [k for k, f in info.fields.items() if f.static] + [k for k, m in info.methods.items() if any(x.static for x in m)]
        inst = self.ix.find_field(c, name)
        raise CompileError(f"{simple(o.data)} has no `{name}`" if o.kind == "class" and not inst else f"`{name}` needs a {simple(o.data)} object" if inst else f"`{name}` is not available from this module in mods", n, suggest(name, opts))

    def widen_field(self, f: Field, n, write=False):
        """Private game fields are opened with an access widener."""
        info = self.ix.get(f.owner)
        if info.user:
            return
        if f.owner.startswith(("java/", "javax/")):
            raise CompileError(f"`{f.name}` is private inside Java itself", n)
        d = descriptor(erase(f.type, dict(info.tparams)))
        if not f.flags & PUBLIC:
            self.prog.wideners.add(f"accessible field {f.owner} {f.name} {d}")
        if write and f.flags & FINAL:
            self.prog.wideners.add(f"mutable field {f.owner} {f.name} {d}")
        self.need_class(f.owner)

    def need_class(self, cname):
        i = self.ix.get(cname)
        while i and not i.user and not i.name.startswith(("java/", "javax/")):
            if not i.flags & PUBLIC:
                self.prog.wideners.add(f"accessible class {i.name}")
            if "$" not in i.name:
                break
            i = self.ix.get(i.name.rsplit("$", 1)[0])

    # ------------------------------------------------------------------ calls

    def x_Call(self, n, want):
        if any(isinstance(a, ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords):
            raise CompileError("* and ** in calls are not supported", n)
        kw = {k.arg: k.value for k in n.keywords}
        t = n.func.value if isinstance(n.func, ast.Attribute) and n.func.attr == "call" else n.func
        c = self
        while c.parent:
            c = c.parent
        if isinstance(t, ast.Name) and t.id == "original" and getattr(c.func, "wraps", None) is not None:
            return self.call_original(self.expr(t), n, kw, c.func.wraps)
        if isinstance(n.func, ast.Attribute):
            o = self.expr(n.func.value)
            if o.kind == "class":
                u = self.user(o.data)
                if u and u.value and not any(m.static for m in self.ix.find_methods(T("class", o.data), n.func.attr)):
                    o = u.value
            if o.kind in ("super", "value"):
                return self.call_method(o, n.func.attr, n.args, kw, n, want)
            f = self.attr(o, n.func.attr, n.func)
        elif isinstance(n.func, ast.Name) and n.func.id == "super" and not self.lookup("super"):
            return E("super", UNKNOWN, "super")
        else:
            f = self.expr(n.func)
        if f.kind == "builtin":
            return self.builtin(f.data, n, kw, want)
        if f.kind == "class":
            return self.construct(f.data, n.args, kw, n, want)
        if f.kind == "decl":
            return f.data(self, n, kw, want)
        if f.kind == "special" and f.data == "long" and len(n.args) == 1:
            e = self.value(n.args[0], LONG)
            if e.type == STRING:
                return E(f"Long.parseLong({e.p()}.strip())", LONG)
            if not unbox(e.type).is_num:
                raise CompileError(f"{show(e.type)} can't become a number", n.args[0])
            return e if e.type == LONG else E(f"((long) {e.p()})", LONG)
        if f.kind == "func":
            k = f.data
            if k[0] == "user":
                return self.call_user(k[1], n, kw)
            if k[0] == "static":
                return self.call_static(k[1], k[2], n.args, kw, n, want)
            if k[0] == "method":
                return self.call_method(k[1], k[2], n.args, kw, n, want)
            if k[0] == "nested":
                raise CompileError(f"`{k[1].name}` needs a type hint on each parameter before it can be called directly", n)
            raise CompileError("give this function a name before calling it", n)
        if f.kind == "value" and f.type.kind == "class" and f.type.name == RT + "Goals$Kind":
            factory = self.prog.decls.goal_factories.get(f.code)
            if factory is None:
                raise CompileError("call a @mod.goal by its own name", n, "for example shout(self)")
            return self.call_user(factory, n, kw)
        if f.kind == "value":
            m = self.ix.functional(f.type) if f.type.kind == "class" else None
            if m is None:
                raise CompileError(f"{show(f.type)} can't be called", n)
            m, args, ret = self.bind([m], n.args, kw, n, "this function", want)
            return self.invoke(f, m, args, n, ret)
        raise CompileError("this can't be called", n)

    def call_original(self, o: E, n, kw, wraps):
        """original(...) in a wrap mixin runs what was there before."""
        ps, ret = wraps
        args = n.args
        if isinstance(n.func, ast.Attribute):
            if len(args) != 1 or not isinstance(args[0], (ast.List, ast.Tuple)):
                raise CompileError("write original(...) with the values to pass", n)
            args = args[0].elts
        if kw or len(args) != len(ps):
            raise CompileError(f"original needs {len(ps)} value{'s' * (len(ps) != 1)}", n, f"original({', '.join(ps)})")
        out = [self.coerce(self.expr(a, t), t, a, f"`{k}`") for a, (k, t) in zip(args, ps.items())]
        return E(f"{o.p()}.call({', '.join(f'({java(t)}) ({c})' if t.kind == 'prim' or c == 'null' else c for c, t in zip(out, ps.values()))})", ret)

    def call_user(self, f: Func, n, kw):
        if f.remote:
            return self.prog.decls.remote_call(self, f, n, kw)
        args = self.match_args(f.name, self.prog.signature(f), n, kw)
        if f.python:
            r = self.prog.ann(f.node.returns, f.module) if f.node.returns is not None else OBJECT
            r = box(r) if r != VOID else OBJECT
            return E(f"pythonite.rt.Worker.<{java(r)}>call({', '.join([q(f.name), f'new com.google.gson.reflect.TypeToken<{java(r)}>(){{}}.getType()', *args])})", cls(TASK, r))
        self.uses.append((f.key, n))
        return E(f"\x03{f.module.name}:{f.jname}\x04({', '.join(args)})", self.prog.return_type(f))

    def match_args(self, name, ps, n, kw):
        kw = dict(kw)
        if len(n.args) > len(ps):
            raise CompileError(f"{name}() takes {len(ps)} argument{'s' * (len(ps) != 1)}, but {len(n.args)} were given", n)
        out = []
        for i, (pn, t, d) in enumerate(ps):
            if i < len(n.args):
                if pn in kw:
                    raise CompileError(f"`{pn}` is given twice", n)
                a = n.args[i]
            elif pn in kw:
                a = kw.pop(pn)
            elif d is not None:
                out.append(self.default(d, t))
                continue
            else:
                raise CompileError(f"{name}() is missing `{pn}` ({show(t)})", n)
            out.append(self.coerce(self.expr(a, t), t, a, f"`{pn}`"))
        for k, v in kw.items():
            raise CompileError(f"{name}() has no parameter `{k}`", v, suggest(k, [p[0] for p in ps]))
        return out

    def default(self, d, t):
        if isinstance(d, str):
            return d
        c = self
        if isinstance(d, tuple):
            c = Ctx(self.prog, d[2])
            c.uses, d = self.uses, d[1]
        return c.coerce(c.expr(d, t), t, d)

    def call_static(self, cname, name, args, kw, n, want) -> E:
        self.touch(cname, n)
        c = T("class", cname)
        for cand in dict.fromkeys((name, camel(name))):
            ms = [m for m in self.ix.find_methods(c, cand) if m.static]
            if ms:
                m, a, ret = self.bind(ms, args, kw, n, f"{simple(cname)}.{name}" if not cname.startswith(RT) else name, want)
                self.check_access(m, None, n)
                own = T("class", m.owner) if self.ix.get(m.owner).interface else c
                gen = f"<{', '.join(java(x, True) for x in self.solved)}>" if self.solved and any("::new" in x for x in a) else ""
                return E(f"{java(own)}.{gen}{m.name}({', '.join(a)})", ret)
        raise CompileError(f"`{name}` needs a {simple(cname)} object", n, f"call it on a value: my_{simple(cname).split('.')[-1].lower()}.{name}(...)")

    def construct(self, cname, args, kw, n, want) -> E:
        info = self.ix.get(cname)
        u = self.user(cname)
        if info.flags & ABSTRACT or info.interface or u and u.enum is not None:
            s = simple(cname).split(".")[-1]
            raise CompileError(f"{simple(cname)} can't be created directly", n, f"make a class that extends it: class My{s}({s}): ..." if not u else None)
        tv = tuple(T("var", a) for a, _ in info.tparams)
        ms = [replace(m, tparams=m.tparams + info.tparams, ret=T("class", cname, tv)) for m in info.methods.get("<init>", [])]
        m, a, ret = self.bind(ms, args, kw, n, simple(cname), want)
        self.check_access(m, None, n)
        self.need_class(cname)
        return E(f"new {java(T('class', cname))}{'<>' if info.tparams else ''}({', '.join(a)})", ret)

    def call_method(self, o: E, name, args, kw, n, want) -> E:
        name = self.plain(name)
        if o.kind == "super":
            return self.call_super(name, args, kw, n, want)
        t = self.receiver(o, name, n)
        if name == "format" and t == STRING:
            raise CompileError('"...".format() is not supported', n, 'use an f-string: f"{value}"')
        find = lambda c: [m for m in self.ix.find_methods(t, c) if not m.static] if t.kind == "class" else []
        exact, ext = ("java", find(name)), ("ext", [m for m in self.prog.ext.get(name, []) if self.fits(t, m)])
        cam = ("java", find(camel(name)) if camel(name) != name else [])
        py = t.kind == "class" and (t == STRING or self.ix.is_sub(t, COLLECTION) or self.ix.is_sub(t, MAP))
        tiers = [x for x in ((ext, exact, cam) if py else (exact, ext, cam)) if x[1]]
        err = None
        for kind, ms in tiers:
            try:
                if kind == "ext":
                    return self.call_ext(o, ms, args, kw, n, name, want)
                m, a, ret = self.bind(ms, args, kw, n, name, want)
                return self.invoke(o, m, a, n, cls(CLASS, erase(t)) if name == "getClass" else ret)
            except NoMatch as x:
                err = err or x
        if err:
            if len(tiers) > 1:
                err.hint = "it can be called as:\n" + "\n".join(listing(ms, k == "ext") for k, ms in tiers)
            raise err
        f = self.attr(o, name, n)
        if f.kind == "value" and f.type.kind == "class" and self.ix.functional(f.type):
            m, a, ret = self.bind([self.ix.functional(f.type)], args, kw, n, name, want)
            return self.invoke(f, m, a, n, ret)
        raise CompileError(f"`{name}` is a value, not a method", n, "remove the ()")

    def call_super(self, name, args, kw, n, want):
        if not self.this:
            raise CompileError("super() only works inside a method", n)
        if name == "__init__":
            raise CompileError("super().__init__(...) must be a line of its own in __init__", n)
        info = self.this.info
        for cand in dict.fromkeys((name, camel(name))):
            for s in (info.super, *info.ifaces):
                ms = [m for m in self.ix.find_methods(s, cand) if not m.flags & ABSTRACT]
                if ms:
                    m, a, ret = self.bind(ms, args, kw, n, name, want)
                    self.thrown(m)
                    return E(f"{java(erase(s)) + '.' if s != info.super else ''}super.{m.name}({', '.join(a)})", ret)
        self.no_member(info.super, name, n)

    def call_ext(self, o, ms, args, kw, n, name, want=None) -> E:
        m, a, ret = self.bind(ms, [Holder(o), *args], kw, n, name, want, skip=1)
        self.touch(m.owner, n)
        return E(f"{java(T('class', m.owner))}.{m.name}({', '.join(a)})", ret)

    def invoke(self, o: E, m: Method, args, n, ret=None) -> E:
        self.check_access(m, o, n)
        return E(f"{o.p()}.{m.name}({', '.join(args)})", ret if ret is not None else erase_var(m.ret, m))

    def check_access(self, m: Method, o, n):
        self.thrown(m)
        info = self.ix.get(m.owner)
        if info is None or info.user or m.flags & PUBLIC or m.flags & PROTECTED and o is not None and o.code == "this":
            return
        if m.owner.startswith(("java/", "javax/")):
            raise CompileError(f"`{m.name}` is private inside Java itself", n)
        self.prog.wideners.add(f"accessible method {m.owner} {m.name} {m.desc}")
        self.need_class(m.owner)

    def thrown(self, m: Method):
        if m.throws:
            self.throws = True

    # ------------------------------------------------------------------ choosing between overloads

    def bind(self, ms, args, kw, n, name, want=None, skip=0):
        """Picks the best overload. Returns (method, argument codes, return type)."""
        cache = {}

        def arg(a, t) -> E:
            if isinstance(a, Holder):
                return a.e
            typed = t if t.kind in ("class", "array", "prim") and not has_vars(t) else None
            key = id(a), typed if isinstance(a, (ast.List, ast.Dict, ast.Set, ast.Tuple, ast.ListComp, ast.IfExp, ast.Call)) else None
            if key not in cache:
                cache[key] = self.expr(a, key[1])
            e = self.maker(cache[key], t)
            return (self.named(e, t, a) if e.type == STRING and e.const is not None and t.kind == "class" else None) or e

        best, fails = None, []
        for m in ms:
            slots, total = self.fill(m, args, kw, fails, arg)
            if slots is None:
                continue
            bounds, guess, names_ = dict(m.tparams), {}, {a for a, _ in m.tparams}
            for i, s in enumerate(slots):
                p = m.params[i]
                if s[0] == "default":
                    total += 0.05
                    continue
                parts = [(a, p.args[0]) for a in s[1]] if s[0] == "var" else [(s[1], p)]
                total += s[0] == "var"
                for a, pt in parts:
                    e = arg(a, pt)
                    c = self.cost(e, subst(pt, guess) if e.kind == "func" else pt, bounds)
                    if c is not None and e.kind != "func":
                        self.unify(pt, self.value_type(e, pt), guess, names_)
                    if c is None:
                        fails.append((m, a, e, pt, m.names[i] if i < len(m.names) else ""))
                        total = None
                        break
                    total += c
                if total is None:
                    break
            if total is not None and (best is None or total < best[0]):
                best = total, m, slots
        if best is None:
            self.no_match(name, ms, fails, n, skip)
        _, m, slots = best
        vars_, tv = {a for a, _ in m.tparams}, {}
        late, codes = [], [None] * len(slots)
        for i, s in enumerate(slots):
            p = m.params[i]
            for a in s[1] if s[0] == "var" else [s[1]] if s[0] == "arg" else []:
                pt = p.args[0] if s[0] == "var" else p
                e = arg(a, pt)
                if e.kind == "func":
                    late.append(i)
                else:
                    self.unify(pt, self.value_type(e, pt), tv, vars_)
        if want is not None and want.kind == "class" and m.ret is not None and m.ret != VOID:
            tw = {}
            self.unify(m.ret, want, tw, vars_)
            for k, v in tw.items():
                tv.setdefault(k, v)
        def final(p):
            t = subst(p, tv)
            return erase_var(t, m) if t.kind == "var" and t.name in vars_ else t
        for i, s in enumerate(slots):
            p = m.params[i]
            if i in late:
                continue
            if s[0] == "default":
                codes[i] = self.default(s[1], final(p))
            elif s[0] == "var":
                codes[i] = ", ".join(self.coerce(arg(a, p.args[0]), final(p.args[0]), a) for a in s[1])
            else:
                codes[i] = self.coerce(arg(s[1], p), final(p), s[1] if s[1].lineno else n, f"`{m.names[i]}`" if i < len(m.names) else "this")
        for i in late:
            p, s = m.params[i], slots[i]
            nodes = s[1] if s[0] == "var" else [s[1]]
            pt = p.args[0] if s[0] == "var" else p
            out = []
            for a in nodes:
                iface = self.ix.functional(subst(pt, tv))
                code, rt = self.function_code(arg(a, pt), iface, a if a.lineno else n)
                out.append(code)
                if rt is not None and rt != VOID:
                    self.unify((self.ix.functional(pt) or iface).ret, rt, tv, vars_)
            codes[i] = ", ".join(out)
        ret = m.ret
        # Java can't always see the type of a chained call such as Builder.of(Rock, ...).build(), so it is spelled out.
        self.solved = [tv.get(k) for k, _ in m.tparams]
        if any(t is None or t.kind != "class" or len(t.args) != len(getattr(self.ix.get(t.name), "tparams", ())) or any(a.kind != "class" for a in t.args) for t in self.solved):
            self.solved = []
        if vars_ and ret is not None:
            ret = subst(ret, tv)
            if ret.kind == "var" and ret.name in vars_:
                b = dict(m.tparams)[ret.name]
                ret = erase(b) if b.kind == "class" and b != OBJECT else UNKNOWN
            elif ret.args:
                ret = T(ret.kind, ret.name, tuple(UNKNOWN if has_vars(a) else a for a in ret.args))
        return m, [c for c in codes if c != ""], ret

    def fill(self, m, args, kw, fails, arg):
        """Matches arguments to one method's parameters by position and name."""
        ps, names_ = m.params, m.names
        slots = [None] * len(ps)
        pos = list(args)
        if m.varargs and ps and (len(pos) != len(ps) or not self.is_array(arg(pos[-1], ps[-1]), ps[-1])):
            if len(pos) >= len(ps) or not kw:
                slots[-1] = ("var", pos[len(ps) - 1:])
                pos = pos[:len(ps) - 1]
        if len(pos) > len(ps):
            fails.append((m, None, f"takes {len(ps)} arguments, not {len(pos)}"))
            return None, 0
        for i, a in enumerate(pos):
            slots[i] = ("arg", a)
        for k, v in kw.items():
            j = next((names_.index(x) for x in (k, camel(k)) if x in names_), None)
            if j is None or slots[j] is not None:
                fails.append((m, v, f"has no parameter called `{k}`" if j is None else f"`{k}` is given twice"))
                return None, 0
            slots[j] = ("arg", v)
        for i, s in enumerate(slots):
            if s is None:
                if m.defaults and i < len(m.defaults) and m.defaults[i] is not None:
                    slots[i] = ("default", m.defaults[i])
                else:
                    fails.append((m, None, f"is missing `{names_[i] if i < len(names_) else i + 1}` ({show(ps[i])})"))
                    return None, 0
        return slots, 0 if m.flags & PUBLIC else 3

    def is_array(self, e, p):
        return e.kind == "value" and (e.type.kind in ("array", "null") or p.args[0] != OBJECT and self.ix.is_sub(e.type, COLLECTION))

    def value_type(self, e: E, p: T) -> T:
        if e.kind == "class":
            u = self.user(e.data)
            return u.value.type if u and u.value and p.name != CLASS else cls(CLASS, T("class", e.data))
        return e.type

    def no_match(self, name, ms, fails, n, skip):
        typed = [f for f in fails if len(f) == 5]
        if len(typed) == 1 and (len(fails) == 1 or len(ms) == 1):
            m, a, e, t, pn = typed[0]
            try:
                self.mismatch(e, t, a if a.lineno else n, f"`{pn}`" if pn else "this")
            except CompileError as x:
                raise NoMatch(x.message, a if a.lineno else n, x.hint)
        if len(fails) == 1:
            raise NoMatch(f"{name}() {fails[0][2]}", fails[0][1] or n, "it is:\n" + listing(ms, skip))
        nodes = {id(f[1]): f for f in typed}
        if len(nodes) == 1 and typed[0][1].lineno:
            _, a, e, _, _ = typed[0]
            raise NoMatch(f"{name}() can't take {show(e.type) if e.kind == 'value' else 'a function' if e.kind == 'func' else 'a class'} here", a, "it can be called as:\n" + listing(ms, skip))
        raise NoMatch(f"these arguments don't fit {name}()", n, "it can be called as:\n" + listing(ms, skip))

    def unify(self, p: T, a: T, tv: dict, vars_: set):
        """Works out type parameters: matching list[E] with list[str] gives E = str."""
        if p.kind == "var" and p.name in vars_:
            if a.kind in ("null", "unknown") or a == VOID:
                return
            a, old = box(a), tv.get(p.name)
            if old is None or old.kind == "unknown" or old != a and old.kind == "class" and self.ix.is_sub(old, a.name):
                tv[p.name] = a
        elif p.kind == a.kind == "array":
            self.unify(p.args[0], a.args[0], tv, vars_)
        elif p.kind == a.kind == "class" and p.args:
            s = self.ix.as_super(a, p.name)
            for x, y in zip(p.args, s.args if s else ()):
                self.unify(x, y, tv, vars_)

    # ------------------------------------------------------------------ functions as values

    def arity(self, e: E):
        k = e.data
        if k[0] in ("static", "method", "ctor"):
            return None
        a = k[1].args if k[0] != "user" else k[1].node.args
        return len(a.args) - len(a.defaults), len(a.args)

    def function_code(self, e: E, m: Method, node, none=None):
        """(Java lambda, result type) for a Python function used as the interface method m."""
        k, ret = e.data, m.ret
        known = not (ret.kind in ("var", "unknown") or has_vars(ret))
        ptypes = [erase_var(p, m) for p in m.params]
        if k[0] in ("lambda", "nested"):
            return self.closure(k, m, ptypes, known, node, none)
        if k[0] == "ctor":
            r = T("class", k[1])
            if known and ret.kind == "class" and not self.ix.is_sub(r, ret.name):
                raise CompileError(f"{simple(k[1])} is not a {show(ret)}", node)
            return f"{java(r)}::new", r
        names_ = [f"a{i}_" for i in range(len(ptypes))]
        given = [E(a, p, simple=True) for a, p in zip(names_, ptypes)]
        if k[0] == "user":
            f = k[1]
            if f.params is None and not f.hint_params:
                f.hint_params = list(ptypes)
            ps = self.prog.signature(f)
            args = [self.coerce(g, p[1], node, f"parameter `{p[0]}` of {f.name}()") for g, p in zip(given, ps)]
            for p in ps[len(given):]:
                if p[2] is None:
                    raise CompileError(f"{f.name}() needs `{p[0]}`, but it is called with {len(given)} arguments here", node)
                args.append(self.default(p[2], p[1]))
            self.uses.append((f.key, node))
            code, r = f"\x03{f.module.name}:{f.jname}\x04({', '.join(args)})", self.prog.return_type(f)
        else:
            hs = [Holder(g, node) for g in given]
            x = self.call_static(k[1], k[2], hs, {}, node, None) if k[0] == "static" else self.call_method(k[1], k[2], hs, {}, node, None)
            code, r = x.code, x.type
        head = "(" + ", ".join(names_) + ") -> "
        return head + self.adapt(code, r, ret, known, node, none), r if not known else ret

    def adapt(self, code, r, ret, known, node, none):
        """The body of a one-call lambda, with the result converted to what the game expects."""
        if ret == VOID:
            return "{ " + code + "; }"
        if r == VOID or known and r.name == TASK and ret.name != TASK:
            return "{ " + code + "; return " + self.none_code(ret, none, node) + "; }"
        if known and r.name == "java/lang/Boolean" and ret != box(BOOL):     # True, False or None
            yes = none is not None and none.endswith(("true", "SUCCESS"))
            t = f"!Boolean.FALSE.equals({code})" if yes else f"Boolean.TRUE.equals({code})"
            return self.coerce(E(t, BOOL), ret, node)
        return self.coerce(E(code, r), ret, node, "the result") if known else code

    def none_code(self, ret, none, node):
        """What a function that returns nothing answers the game."""
        if none is not None:
            return none
        if ret.name == RESULT:
            return java(ret) + ".PASS"
        if ret.kind == "prim":
            raise CompileError(f"this function should return {show(ret)}", node)
        return "null"

    def closure(self, k, m, ptypes, known, node, none):
        fn, home, ret = k[1], k[2], m.ret
        is_def = k[0] == "nested"
        f = Func(fn.name, fn, home.mod, is_async=isinstance(fn, ast.AsyncFunctionDef), jname=fn.name) if is_def else None
        body = fn.body if is_def else [located(ast.Expr(fn.body), fn.body)]
        c = self.prog.Body(self.prog, home.mod, f, None, parent=home)
        params = fn.args.args
        need = len(params) - len(fn.args.defaults)
        if need > len(ptypes):
            raise CompileError(f"this function takes {need} parameters, but it is called with {len(ptypes)}", params[-1] if params else fn)
        c.scope = analyse(body, [x.arg for x in params], bool(f and f.is_async))
        names_, head = [], []
        for i, t in enumerate(ptypes):
            if i >= len(params):
                names_.append(self.fresh("unused"))
                continue
            x = params[i]
            jn = self.fresh(ident(x.arg))
            names_.append(jn)
            if x.annotation is not None:
                a = self.prog.ann(x.annotation, self.mod)
                if a.kind == t.kind == "class" and not self.ix.is_sub(t, a.name):
                    head.append(f"var {jn}c = ({java(a)}) {jn};")
                    jn, t = jn + "c", a
            i2 = c.scope.vars.get(x.arg)
            if i2 and i2.cell:
                head.append(f"final {PY}.Ref<{java(t, True)}> {jn}r = new {PY}.Ref<>({jn});")
                c.vars[x.arg] = Var(x.arg, t, jn + "r", True)
            else:
                c.vars[x.arg] = Var(x.arg, t, jn)
        for x, d in list(zip(params[::-1], fn.args.defaults[::-1])):
            if x.arg not in c.vars:
                e = home.value(d)
                jn = self.fresh(ident(x.arg))
                head.append(f"final var {jn} = {e.code};")
                c.vars[x.arg] = Var(x.arg, e.type, jn)
        sig_ = "(" + ", ".join(names_) + ") -> "
        if is_def:
            if known and not f.is_async:
                c.func_ret = ret
            c.none = none
            lines = c.compile_nested(fn)
            rt = c.result_type() if not f.is_async else cls(TASK, OBJECT)
            if ret != VOID and f.is_async:
                raise CompileError("an async function can't be used here, because the game needs the answer right away", node)
            lines = [(0, p, None) for p in head + c.pro] + lines
            if ret != VOID and rt == VOID and not known:
                lines.append((0, "return null;", None))
                rt = OBJECT
        else:
            x = c.expr(fn.body, ret if known and ret != VOID else None)
            if x.kind == "func":
                raise CompileError("this function is not called", fn.body, "add ()")
            if x.kind == "class":
                x = c.value(fn.body)
            pre = head + c.pro
            if ret == VOID:
                rt, text = VOID, c.statement(x, fn.body) + ";"
            elif x.type == VOID:
                rt, text = ret if known else OBJECT, f"{x.code}; return {self.none_code(ret, none, fn.body) if known else 'null'};"
            else:
                rt = ret if known else x.type
                code = c.coerce(x, ret, fn.body, "the result") if known else x.code
                if not pre and not c.throws:
                    return sig_ + code, rt
                text = f"return {code};"
            if not pre and not c.throws and "\n" not in text:
                return sig_ + "{ " + text + " }", rt
            lines = [(0, p, None) for p in pre] + [(0, text, fn.lineno)]
        if c.throws:
            lines = guard(lines)
        return sig_ + "{" + inline(lines) + "}", rt

    def x_Lambda(self, n, want):
        return E("", UNKNOWN, "func", ("lambda", n, self))

    def statement(self, x: E, node) -> str:
        """An expression as a Java statement."""
        c = strip(x.code)
        if is_call(c) or re.match(r"^[\w.]+ = ", c):
            return c
        if not isinstance(node, (ast.Call, ast.NamedExpr, ast.Await)):
            raise CompileError("this line does nothing with its value", node, "did you mean to assign it, or to call something with ()?")
        return f"var {self.fresh('unused')} = {x.code}"

    # ------------------------------------------------------------------ operators

    def x_BinOp(self, n, want):
        return self.binop(type(n.op).__name__, self.value(n.left), self.value(n.right), n)

    def binop(self, op, a: E, b: E, n) -> E:
        ta, tb, sym = unbox(a.type), unbox(b.type), SYMBOLS[op]
        if ta.is_num and tb.is_num:
            return self.arithmetic(op, a, b, ta, tb, n)
        if ta == tb == BOOL and op in ("BitAnd", "BitOr", "BitXor"):
            return E(f"({a.code} {sym} {b.code})", BOOL)
        text = cls(COMPONENT)
        if op == "Add" and (self.ix.is_sub(a.type, COMPONENT) or self.ix.is_sub(b.type, COMPONENT)):
            return E(f"net.minecraft.network.chat.Component.empty().append({self.coerce(a, text, n)}).append({self.coerce(b, text, n)})", MUTABLE)
        if STRING in (a.type, b.type):
            if op == "Add" and a.type == b.type:
                return E(f"({a.code} + {b.code})", STRING)
            if op == "Mult" and INT in (ta, tb):
                s, i = (a, b) if tb == INT else (b, a)
                return E(f"{PY}.mul({s.code}, {i.code})", STRING)
            if op in ("Add", "Mod"):
                raise CompileError(f"can't add str and {show(b.type if a.type == STRING else a.type)}" if op == "Add" else '"%" formatting is not supported', n, 'use an f-string: f"text {value}"')
        la, lb = self.ix.as_super(a.type, LIST), self.ix.as_super(b.type, LIST)
        if op == "Add" and la and lb:
            el = next((x.args[0] for x in (la, lb) if x.args and x.args[0].kind != "unknown"), UNKNOWN)
            return E(f"{PY}.{'<' + java(el, True) + '>' if el.kind != 'unknown' else ''}concat({a.code}, {b.code})", cls(LIST, el))
        if op == "Mult" and la and tb == INT:
            return E(f"{PY}.mul({a.code}, {b.code})", a.type)
        if op in ("BitOr", "BitAnd", "Sub") and self.ix.is_sub(a.type, SET) and self.ix.is_sub(b.type, COLLECTION):
            f = {"BitOr": "union", "BitAnd": "intersection", "Sub": "difference"}[op]
            return E(f"pythonite.rt.PyExt.{f}({a.code}, {b.code})", a.type)
        r = self.vector(op, a, b, tb, n) if a.type.kind == "class" else None
        if r:
            return r
        d = {"Add": "__add__", "Sub": "__sub__", "Mult": "__mul__", "Div": "__truediv__", "Mod": "__mod__", "FloorDiv": "__floordiv__"}.get(op)
        ms = self.ix.find_methods(a.type, d) if d and a.type.kind == "class" else []
        if ms:
            m, args, ret = self.bind(ms, [Holder(b, n)], {}, n, d)
            return self.invoke(a, m, args, n, ret)
        raise CompileError(f"`{sym}` does not work between {show(a.type)} and {show(b.type)}", n)

    def arithmetic(self, op, a, b, ta, tb, n):
        rt, sym = num_max(ta, tb, INT), SYMBOLS[op]
        if op in ("Add", "Sub", "Mult"):
            v = None
            if a.const is not None and b.const is not None:
                v = {"Add": a.const + b.const, "Sub": a.const - b.const, "Mult": a.const * b.const}[op]
                if isinstance(v, int) and abs(v) > 0x7FFFFFFF:
                    raise CompileError("this number is too big for int", n, "ints go up to 2147483647; write 2147483648 style constants directly to get a long")
            return E(f"({a.code} {sym} {b.code})", rt, const=v, simple=a.simple and b.simple)
        if op == "Div":
            return E(f"((double) {a.p()} / {b.p()})", DOUBLE, simple=a.simple and b.simple)
        if op == "Pow" and (rt == LONG or rt == INT and not (isinstance(b.const, int) and b.const >= 0)):
            if rt == LONG or isinstance(b.const, int):
                return E(f"Math.pow({a.code}, {b.code})", DOUBLE)
        if op in ("FloorDiv", "Mod", "Pow"):
            f = {"FloorDiv": "floordiv", "Mod": "mod", "Pow": "pow"}[op]
            return E(f"{PY}.{f}({a.code}, {b.code})", widen_local(rt))
        if ta.name in WHOLE and tb.name in WHOLE and op in SYMBOLS and op != "MatMult":
            return E(f"({a.code} {sym} {b.code})", rt)
        raise CompileError(f"`{sym}` needs whole numbers", n)

    def vector(self, op, a, b, tb, n):
        """Positions: pos + (0, 1, 0), pos * 2, a - b."""
        vec, block = a.type.name == VEC3, self.ix.is_sub(a.type, BLOCKPOS)
        if not (vec or block):
            return None
        if op in ("Add", "Sub"):
            if block and (b.type.name == VEC3 or b.type.name == TUPLE + "3" and any(x.name == "java/lang/Double" for x in b.type.args)):
                a, vec = E(self.coerce(a, cls(VEC3), n), cls(VEC3)), True
            if vec:
                c = f"net.minecraft.world.phys.Vec3.atLowerCornerOf({b.code})" if self.ix.is_sub(b.type, VEC3I) else self.coerce(b, cls(VEC3), n)
                return E(f"{a.p()}.{'add' if op == 'Add' else 'subtract'}({c})", cls(VEC3))
            c = b.code if self.ix.is_sub(b.type, VEC3I) else self.coerce(b, cls(BLOCKPOS), n)
            return E(f"{a.p()}.{'offset' if op == 'Add' else 'subtract'}({c})", cls(BLOCKPOS))
        if op in ("Mult", "Div") and vec and tb.is_num:
            return E(f"{a.p()}.scale({b.code if op == 'Mult' else '1.0 / ' + b.p()})", cls(VEC3))
        if op == "Mult" and block and tb == INT:
            return E(f"{a.p()}.multiply({b.code})", cls(BLOCKPOS))
        return None

    def x_UnaryOp(self, n, want):
        if isinstance(n.op, ast.Not):
            return E(f"!{wrap(self.cond(n.operand))}", BOOL)
        e = self.value(n.operand, want)
        t = unbox(e.type)
        if isinstance(n.op, ast.USub):
            if t.is_num:
                c = -e.const if e.const is not None else None
                return E(f"-{e.code}" if e.const is not None and not e.code.startswith(("-", "(")) else f"(-{e.p()})", num_max(t, INT), const=c, simple=e.simple)
            if t.name == VEC3:
                return E(f"{e.p()}.scale(-1)", t)
        elif isinstance(n.op, ast.UAdd) and t.is_num:
            return e
        elif t.name in WHOLE:
            return E(f"(~{e.p()})", num_max(t, INT))
        raise CompileError(f"this sign does not work on {show(e.type)}", n)

    def x_BoolOp(self, n, want):
        """`a or b` gives one of its values, as in Python."""
        saved, es, both = dict(self.narrow), [], isinstance(n.op, ast.And)
        for v in n.values:
            es.append(self.value(v, want))
            self.narrow.update(self.checks(v, both))
        self.narrow = saved
        if all(unbox(e.type) == BOOL for e in es):
            return E(self.cond(n), BOOL)
        t = es[-1].type
        for e in es[:-1]:
            t = self.join(t, e.type, n)
        out = self.coerce(es[-1], t, n)
        for e, v in list(zip(es, n.values))[-2::-1]:
            first = kept = e
            if not e.simple:
                x = self.declare_tmp("or", e.type)
                first, kept = replace(e, code=f"({x} = {e.code})"), replace(e, code=x)
            keep = self.coerce(kept, t, v)
            a, b = (out, keep) if both else (keep, out)
            out = f"({self.truth(first, v)} ? {a} : {b})"
        return E(out, t)

    def declare_tmp(self, base, t: T):
        c = self
        while not isinstance(c, self.prog.Body) and c.parent:
            c = c.parent
        x = self.fresh(base)
        if not getattr(c, "is_async", False):
            c.pro.append(f"{java(t)} {x};")
            return x
        # After an await the code runs in a Java lambda, which may not assign an outer variable:
        # keep the value inside an object that never changes.
        if t.kind == "prim":
            c.pro.append(f"final {java(t)}[] {x} = new {java(t)}[1];")
            return f"{x}[0]"
        c.pro.append(f"final {PY}.Ref<{java(t, True)}> {x} = new {PY}.Ref<>(null);")
        return f"{x}.v"

    def x_IfExp(self, n, want):
        c, saved = self.cond(n.test), dict(self.narrow)
        self.narrow = {**saved, **self.checks(n.test, True)}
        a = self.value(n.body, want)
        self.narrow = {**saved, **self.checks(n.test, False)}
        b = self.value(n.orelse, want)
        self.narrow = saved
        t = want if want is not None and want != OBJECT and want.kind in ("prim", "class") and not has_vars(want) and self.cost(a, want) is not None and self.cost(b, want) is not None else self.join(a.type, b.type, n)
        return E(f"({c} ? {self.coerce(a, t, n.body)} : {self.coerce(b, t, n.orelse)})", t)

    def x_Compare(self, n, want):
        parts, left, lnode = [], self.value(n.left), n.left
        for i, (op, r) in enumerate(zip(n.ops, n.comparators)):
            o = type(op).__name__
            if o in ("In", "NotIn") and isinstance(r, (ast.List, ast.Tuple, ast.Set)):
                parts.append(self.in_literal(o, left, r, lnode))
                continue
            right = later = self.value(r)
            if i + 1 < len(n.ops) and not right.simple:
                x = self.declare_tmp("c", right.type)
                right, later = replace(right, code=f"({x} = {right.code})"), E(x, right.type, simple=True)
            parts.append(self.compare(o, left, right, lnode, r, n))
            left, lnode = later, r
        return E(parts[0] if len(parts) == 1 else "(" + " && ".join(parts) + ")", BOOL)

    def compare(self, o, a: E, b: E, na, nb, n) -> str:
        ta, tb = unbox(a.type), unbox(b.type)
        if o in ("In", "NotIn"):
            return ("!" if o == "NotIn" else "") + self.contains(a, b, na, n)
        if o not in ("Is", "IsNot", "Eq", "NotEq"):
            s = {"Lt": "<", "LtE": "<=", "Gt": ">", "GtE": ">="}[o]
            if ta.is_num and tb.is_num:
                return f"({a.code} {s} {b.code})"
            if ta.is_num or tb.is_num or NULL in (a.type, b.type) or not self.related(a.type, b.type):
                raise CompileError(f"can't compare {show(a.type)} with {show(b.type)}", n)
            return f"({PY}.cmp({a.code}, {b.code}) {s} 0)"
        s = "==" if o in ("Is", "Eq") else "!="
        neg = "" if s == "==" else "!"
        if NULL in (a.type, b.type):
            x = a if b.type == NULL else b
            if x.type.kind == "prim":
                raise CompileError(f"this is always {show(x.type)}, never None", n)
            return f"({a.code} {s} {b.code})"
        never = lambda: CompileError(f"comparing {show(a.type)} with {show(b.type)} is always False", n)
        if ta.kind == "prim" or tb.kind == "prim":
            if ta.kind != tb.kind or ta.is_num != tb.is_num:
                if OBJECT in (a.type, b.type):
                    return f"{neg}{PY}.eq({a.code}, {b.code})"
                raise never()
            return f"({a.code} {s} {b.code})" if a.type.kind == b.type.kind else f"{neg}{PY}.eq({a.code}, {b.code})"
        for x, y, ny in ((a, b, nb), (b, a, na)):
            for box_, inner, get in ((ITEMSTACK, ITEM, "getItem"), (STATE, BLOCK, "getBlock")):
                if x.type.name == box_ != y.type.name and self.cost(y, cls(inner)) is not None:
                    return f"({x.p()}.{get}() {s} {self.coerce(y, cls(inner), ny)})"
            if y.type == STRING and x.type not in (STRING, OBJECT) and x.type.kind == "class":
                if self.cost(y, x.type) is None:
                    raise never()
                return f"{neg}{PY}.eq({x.code}, {self.coerce(y, x.type, ny)})"
        if a.type.kind == b.type.kind == "class" and not self.related(a.type, b.type):
            raise never()
        i = self.ix.get(a.type.name) if a.type.kind == "class" else None
        if o in ("Is", "IsNot") or i and i.flags & ENUM:
            return f"({a.code} {s} {b.code})"
        return f"{neg}{PY}.eq({a.code}, {b.code})"

    def in_literal(self, o, a: E, r, na):
        neg = "!" if o == "NotIn" else ""
        base = {ITEMSTACK: ITEM, STATE: BLOCK}.get(a.type.name)
        left = E(self.coerce(a, cls(base), na), cls(base)) if base else a
        els = []
        for x in r.elts:
            e = self.value(x)
            els.append(self.coerce(e, left.type, x) if left.type.kind == "class" and left.type != OBJECT else e.code)
        return f"{neg}{PY}.in({left.code}, {PY}.<Object>list({', '.join(els)}))"

    def contains(self, a: E, b: E, na, n) -> str:
        if b.type == STRING:
            if a.type != STRING:
                raise CompileError(f"only text can be `in` text, not {show(a.type)}", n)
            return f"{PY}.in({a.code}, {b.code})"
        for t in (COLLECTION, MAP, ITERABLE):
            c = self.ix.as_super(b.type, t) if b.type.kind == "class" else None
            if c:
                el = c.args[0] if c.args else UNKNOWN
                code = self.coerce(a, el, na) if el.kind == "class" and el != OBJECT and self.cost(a, el) is not None else a.code
                return f"{PY}.in({code}, {b.code})"
        ms = [m for m in self.ix.find_methods(b.type, "contains") if len(m.params) == 1 and m.ret == BOOL] if b.type.kind == "class" else []
        if ms:
            m, args, ret = self.bind(ms, [Holder(a, na)], {}, n, "in")
            return self.invoke(b, m, args, n, ret).code
        raise CompileError(f"`in` does not work with {show(b.type)}", n)

    def related(self, a: T, b: T) -> bool:
        """Could a value be both types?"""
        if a.kind != "class" or b.kind != "class" or self.ix.is_sub(a, b.name) or self.ix.is_sub(b, a.name):
            return True
        ia, ib = self.ix.get(a.name), self.ix.get(b.name)
        return not ia or not ib or ia.interface and not ib.flags & FINAL or ib.interface and not ia.flags & FINAL

    # ------------------------------------------------------------------ collections

    @staticmethod
    def known(want, i=0):
        a = want.args[i] if want is not None and want.kind == "class" and len(want.args) > i else None
        return a if a is not None and a.kind == "class" and a != OBJECT else None

    def elem(self, es, want, n):
        if want is not None:
            return want
        t = UNKNOWN
        for e in es:
            t = self.join(t, e.type, n)
        return box(widen_local(t))

    def item(self, x, want):
        e = self.expr(x, want)
        return e if e.kind == "func" and want is not None else self.value(x, want)

    def x_List(self, n, want, name=LIST):
        if want is not None and want.kind == "array":
            el = erase(want.args[0])
            return E(f"new {java(el)}[]{{{', '.join(self.coerce(self.expr(x, el), el, x) for x in n.elts)}}}", want)
        w = self.known(want)
        es = [self.item(x, w) for x in n.elts]
        el = self.elem(es, w, n)
        g = f"<{java(el, True)}>" if el.kind not in ("unknown", "null") else ""
        return E(f"{PY}.{g}{'set' if name == SET else 'list'}({', '.join(self.coerce(e, el, x) for e, x in zip(es, n.elts))})", cls(name, el))

    def x_Set(self, n, want):
        return self.x_List(n, want, SET)

    def x_Tuple(self, n, want):
        if want is not None and (want.kind == "array" or want.name in (LIST, COLLECTION, ITERABLE)):
            return self.x_List(n, want)
        k = len(n.elts)
        if not 2 <= k <= 4:
            raise CompileError("tuples can have 2 to 4 values", n, "use a list [ ], or a class with @dataclass")
        ws = [self.known(want, i) if want is not None and want.name == f"{TUPLE}{k}" else None for i in range(k)]
        es = [self.value(x, w) for x, w in zip(n.elts, ws)]
        ts = [w or box(widen_local(e.type)) for e, w in zip(es, ws)]
        return E(f"new {java(cls(f'{TUPLE}{k}'))}<>({', '.join(self.coerce(e, t, x) for e, t, x in zip(es, ts, n.elts))})", cls(f"{TUPLE}{k}", *ts))

    def x_Dict(self, n, want):
        if None in n.keys:
            raise CompileError("** in a dict is not supported", n)
        kw, vw = self.known(want), self.known(want, 1)
        ks, vs = [self.value(k, kw) for k in n.keys], [self.item(v, vw) for v in n.values]
        kt, vt = self.elem(ks, kw, n), self.elem(vs, vw, n)
        code = f"{PY}.{f'<{java(kt, True)}, {java(vt, True)}>' if kt.kind != 'unknown' else ''}dict()"
        for k, v, kn, vn in zip(ks, vs, n.keys, n.values):
            code = f"{PY}.put({code}, {self.coerce(k, kt, kn)}, {self.coerce(v, vt, vn)})"
        return E(code, cls(MAP, kt, vt))

    def comp(self, n, want, kind):
        c = self.prog.Body(self.prog, self.mod, None, None, parent=self)
        c.is_comp = True
        parts = [n.key, n.value] if kind == "dict" else [n.elt]
        c.scope = analyse([ast.Expr(x) for x in parts + [i for g in n.generators for i in g.ifs]])
        out = self.fresh("out")
        for g in n.generators:
            c.open_for(g.target, g.iter, n)
            for i in g.ifs:
                c.emit(f"if (!{wrap(c.cond(i))}) continue;", i)
                c.narrow.update(c.checks(i, True))
        kw, vw = self.known(want), self.known(want, 1)
        if kind == "dict":
            k, v = c.value(n.key, kw), c.value(n.value, vw)
            kt, vt = kw or box(widen_local(k.type)), vw or box(widen_local(v.type))
            c.emit(f"{out}.put({c.coerce(k, kt, n.key)}, {c.coerce(v, vt, n.value)});", n)
            t = cls(MAP, kt, vt)
            new = f"new java.util.LinkedHashMap<{java(kt)}, {java(vt)}>()"
        else:
            e = c.value(n.elt, kw)
            et = kw or box(widen_local(e.type))
            c.emit(f"{out}.add({c.coerce(e, et, n.elt)});", n)
            t = cls(SET if kind == "set" else LIST, et)
            new = f"new java.util.{'LinkedHashSet' if kind == 'set' else 'ArrayList'}<{java(et)}>()"
        for _ in n.generators:
            c.close()
        lines = [(0, p, None) for p in c.pro] + [(0, f"{java(t)} {out} = {new};", None)] + c.lines + [(0, f"return {out};", None)]
        if c.throws:
            lines = guard(lines)
        return E(f"{PY}.<{java(t)}>run(() -> {{{inline(lines)}}})", t)

    def x_ListComp(self, n, want):
        if want is not None and want.kind == "array":
            return E(self.coerce(self.comp(n, None, "list"), want, n), want)
        return self.comp(n, want, "list")

    x_GeneratorExp = x_ListComp

    def x_SetComp(self, n, want):
        return self.comp(n, want, "set")

    def x_DictComp(self, n, want):
        return self.comp(n, want, "dict")

    def x_NamedExpr(self, n, want):
        c = self
        while c and not (isinstance(c, self.prog.Body) and c.scope and n.target.id in c.scope.vars):
            c = c.parent
        if c is None:
            raise CompileError("`:=` can't be used here", n)
        e = self.value(n.value)
        v = c.walrus(n.target.id, e, n)
        return E(f"({v.jname}{'.v' if v.cell else ''} = {self.coerce(e, v.type, n)})", v.type)

    def x_Await(self, n, want):
        raise CompileError("`await` only works inside `async def`, on a line of its own or in a simple expression", n)

    def x_Subscript(self, n, want):
        o = self.expr(n.value)
        if o.kind == "class" and not self.user(o.data):
            return o            # EntityType[Goblin]
        o = self.value(n.value) if o.kind != "value" else o
        t = o.type
        if isinstance(n.slice, ast.Slice):
            s = n.slice
            a, b, st = (self.coerce(self.value(x), INT, x, "a slice") if x is not None else d for x, d in ((s.lower, "null"), (s.upper, "null"), (s.step, "1")))
            if t == STRING or t.kind == "class" and self.ix.is_sub(t, LIST):
                return E(f"{PY}.slice({o.code}, {a}, {b}, {st})", t if t == STRING else self.ix.as_super(t, LIST))
            raise CompileError(f"slices work on str and list, not on {show(t)}", n)
        l, m = (self.ix.as_super(t, x) for x in (LIST, MAP))
        i = self.value(n.slice, self.known(m))
        if t.name.startswith(TUPLE):
            k = int(t.name[-1])
            if not isinstance(i.const, int) or not -k <= i.const < k:
                raise CompileError(f"use a number from 0 to {k - 1} for this tuple", n.slice)
            return E(f"{o.p()}.{'abcde'[i.const % k]}()", unbox(t.args[i.const % k]) if t.args else UNKNOWN)
        if t == STRING or l:
            return E(f"{PY}.get({o.code}, {self.coerce(i, INT, n.slice, 'the index')})", STRING if t == STRING else l.args[0] if l.args else UNKNOWN)
        if t.kind == "array":
            c, el = self.coerce(i, INT, n.slice, "the index"), t.args[0]
            return E(f"{o.p()}[{c}]" if el.kind == "prim" else f"{PY}.get({o.code}, {c})", el)
        if m:
            return E(f"{PY}.get({o.code}, {self.coerce(i, m.args[0], n.slice, 'the key') if m.args else i.code})", m.args[1] if m.args else UNKNOWN)
        for name in ("__getitem__", "get"):
            ms = [x for x in self.ix.find_methods(t, name) if len(x.params) == 1 and not x.static] if t.kind == "class" else []
            if ms:
                mm, args, ret = self.bind(ms, [Holder(i, n.slice)], {}, n, "[ ]")
                return self.invoke(o, mm, args, n, ret)
        raise CompileError(f"[ ] does not work on {show(t)}", n)

    # ------------------------------------------------------------------ builtins

    def iterate(self, node) -> tuple:
        """(iterable code, element type) for something that can be looped over."""
        e = self.value(node)
        t = e.type
        if t == STRING:
            return f"{PY}.toList({e.code})", STRING
        if t.kind == "array":
            return (e.code, t.args[0])
        for name, code in ((MAP, f"{e.p()}.keySet()"), (ITERABLE, e.code), ("java/util/stream/Stream", f"{e.p()}.toList()")):
            s = self.ix.as_super(t, name)
            if s:
                return code, s.args[0] if s.args else UNKNOWN
        raise CompileError(f"can't loop over {show(t)}", node, "use range(...)" if unbox(t).is_num else None)

    def listed(self, node):
        """Like iterate, but arrays become lists."""
        code, el = self.iterate(node)
        return (f"{PY}.toList({code})", el) if self.value(node).type.kind == "array" else (code, el)

    def key_fn(self, node, el):
        if node is None:
            return "null"
        return self.function_code(self.expr(node), Method("apply", PUBLIC, "", (box(el),), T("var", "R"), names=("x",)), node)[0]

    def builtin(self, name, n, kw, want) -> E:
        a = n.args

        def need(lo, hi=None, *keys):
            if not lo <= len(a) <= (hi or lo) or set(kw) - set(keys):
                raise CompileError(f"wrong arguments for {name}()", n)
        if name in N.EXCEPTIONS:
            need(0, 1)
            c = "java/lang/RuntimeException" if name in ("Exception", "BaseException") else N.EXCEPTIONS[name]
            return E(f"new {java(cls(c))}({f'{PY}.str({self.value(a[0]).code})' if a else q('')})", cls(c))
        f = getattr(self, "b_" + name, None)
        if f:
            return f(n, a, kw, need, want)
        raise CompileError(f"{name}() is not available in mods", n)

    def b_print(self, n, a, kw, need, want):
        need(0, 99)
        return E(f"{PY}.print({', '.join('(Object) null' if e.type == NULL else f'(Object) {e.p()}' if len(a) == 1 else e.code for e in map(self.value, a))})", VOID)

    def b_len(self, n, a, kw, need, want):
        need(1)
        e = self.value(a[0])
        if e.type.kind == "class" and self.ix.find_methods(e.type, "__len__"):
            return E(f"{e.p()}.__len__()", INT)
        if e.type.kind == "array":
            return E(f"{e.p()}.length", INT)
        self.iterate(a[0])
        return E(f"{PY}.len({e.code})", INT)

    def b_range(self, n, a, kw, need, want):
        need(1, 3)
        return E(f"{PY}.range({', '.join(self.coerce(self.value(x), INT, x, 'range()') for x in a)})", cls(LIST, box(INT)))

    def b_str(self, n, a, kw, need, want):
        need(0, 1)
        return E(f"{PY}.str({self.value(a[0]).code})", STRING) if a else E('""', STRING, const="")

    def b_repr(self, n, a, kw, need, want):
        need(1)
        return E(f"{PY}.repr({self.value(a[0]).code})", STRING)

    def b_int(self, n, a, kw, need, want, f="toInt", t=INT):
        need(0, 1)
        if not a:
            return E("0" if t == INT else "0.0", t)
        e = self.value(a[0])
        s = unbox(e.type)
        if e.type == STRING or s == BOOL and t == INT:
            return E(f"{PY}.{f}({e.code})", t)
        if not s.is_num:
            raise CompileError(f"{show(e.type)} can't become a number", a[0])
        if e.type == t:
            return e
        if e.type.kind != "prim" and s != t:      # Java can't turn a Double into an int at once
            return E(f"(({t.name}) ({s.name}) {e.p()})", t, simple=e.simple)
        return E(f"(({t.name}) {e.p()})", t, simple=e.simple)

    def b_float(self, n, a, kw, need, want):
        return self.b_int(n, a, kw, need, want, "toFloat", DOUBLE)

    def b_bool(self, n, a, kw, need, want):
        need(1)
        return E(self.truth(self.value(a[0]), a[0]), BOOL)

    def b_abs(self, n, a, kw, need, want):
        need(1)
        e = self.value(a[0])
        if not unbox(e.type).is_num:
            raise CompileError(f"abs() needs a number, not {show(e.type)}", n)
        return E(f"Math.abs({e.code})", unbox(e.type))

    def b_round(self, n, a, kw, need, want):
        need(1, 2)
        return E(f"{PY}.round({', '.join(self.coerce(self.value(x), t, x) for x, t in zip(a, (DOUBLE, INT)))})", INT if len(a) == 1 else DOUBLE)

    def b_min(self, n, a, kw, need, want, name="min"):
        need(1, 99, "key")
        if len(a) == 1:
            it, el = self.listed(a[0])
            return E(f"{PY}.{name}({it}, {self.key_fn(kw.get('key'), el)})", unbox(el))
        es = [self.value(x) for x in a]
        t = es[0].type
        for e in es[1:]:
            t = self.join(t, e.type, n)
        if unbox(t).is_num and not kw:
            code = es[0].code
            for e in es[1:]:
                code = f"Math.{name}({code}, {e.code})"
            return E(code, unbox(t))
        return E(f"{PY}.{name}({PY}.<{java(t, True)}>list({', '.join(self.coerce(e, t, x) for e, x in zip(es, a))}), {self.key_fn(kw.get('key'), t)})", t)

    def b_max(self, n, a, kw, need, want):
        return self.b_min(n, a, kw, need, want, "max")

    def b_sum(self, n, a, kw, need, want):
        need(1)
        it, el = self.listed(a[0])
        if not unbox(el).is_num:
            raise CompileError(f"can't sum {show(el)}", n)
        return E(f"{PY}.sumInt({it})", INT) if unbox(el) == INT else E(f"{PY}.sumFloat({it})", DOUBLE)

    def b_sorted(self, n, a, kw, need, want):
        need(1, 1, "key", "reverse")
        it, el = self.listed(a[0])
        return E(f"{PY}.sorted({it}, {self.key_fn(kw.get('key'), el)}, {self.cond(kw['reverse']) if 'reverse' in kw else 'false'})", cls(LIST, box(el)))

    def b_reversed(self, n, a, kw, need, want):
        need(1)
        it, el = self.listed(a[0])
        return E(f"{PY}.<{java(el, True)}>reversed({it})", cls(LIST, box(el)))

    def b_any(self, n, a, kw, need, want, name="any"):
        need(1)
        return E(f"{PY}.{name}({self.listed(a[0])[0]})", BOOL)

    def b_all(self, n, a, kw, need, want):
        return self.b_any(n, a, kw, need, want, "all")

    def b_enumerate(self, n, a, kw, need, want):
        need(1, 2, "start")
        it, el = self.listed(a[0])
        st = kw.get("start") or (a[1] if len(a) > 1 else None)
        return E(f"{PY}.<{java(el, True)}>enumerate({it}, {self.coerce(self.value(st), INT, st) if st is not None else 0})", cls(ITERABLE, cls(TUPLE + "2", box(INT), box(el))))

    def b_zip(self, n, a, kw, need, want):
        need(2)
        (i1, e1), (i2, e2) = self.listed(a[0]), self.listed(a[1])
        return E(f"{PY}.<{java(e1, True)}, {java(e2, True)}>zip({i1}, {i2})", cls(ITERABLE, cls(TUPLE + "2", box(e1), box(e2))))

    def b_list(self, n, a, kw, need, want, name=LIST):
        need(0, 1)
        if not a:
            return self.x_List(located(ast.List(elts=[]), n), want, name)
        it, el = self.iterate(a[0])
        return E(f"{PY}.{f'<{java(el, True)}>' if el.kind != 'unknown' and el != STRING else ''}{'toSet' if name == SET else 'toList'}({it})", cls(name, box(el)))

    def b_set(self, n, a, kw, need, want):
        return self.b_list(n, a, kw, need, want, SET)

    def b_dict(self, n, a, kw, need, want):
        if kw:
            raise CompileError('write {"key": value} instead of dict(key=value)', n)
        need(0, 1)
        if not a:
            return self.x_Dict(located(ast.Dict(keys=[], values=[]), n), want)
        e = self.value(a[0])
        m = self.ix.as_super(e.type, MAP)
        if not m:
            raise CompileError("dict() needs a dict", a[0])
        return E(f"{PY}.<{', '.join(java(x, True) for x in m.args)}>toDict({e.code})", m)

    def b_isinstance(self, n, a, kw, need, want):
        need(2)
        e, out = self.value(a[0]), []
        for x in a[1].elts if isinstance(a[1], ast.Tuple) else [a[1]]:
            t = box(self.prog.ann(x, self.mod))
            self.touch(t.name, x)
            self.user(t.name)       # a class of a file that comes later has no parents yet
            if e.type.kind == "prim" or not self.related(e.type, t):
                raise CompileError(f"{show(e.type)} can never be a {show(t)}", n)
            self.need_class(t.name)
            out.append(f"{e.p()} instanceof {java(erase(t))}")
        return E("(" + " || ".join(out) + ")", BOOL)

    def b_chr(self, n, a, kw, need, want):
        need(1)
        return E(f"{PY}.chr({self.coerce(self.value(a[0]), INT, a[0])})", STRING)

    def b_ord(self, n, a, kw, need, want):
        need(1)
        return E(f"{PY}.ord({self.coerce(self.value(a[0]), STRING, a[0])})", INT)

    def b_type(self, n, a, kw, need, want):
        need(1)
        e = self.value(a[0])
        return E(f"{e.p()}.getClass()", cls(CLASS, erase(e.type)))


def guard(lines):
    """Java wants checked exceptions declared; Python has no such thing."""
    return [(0, "try {", None)] + [(i + 1, t, ln) for i, t, ln in lines] + [(0, f"}} catch (Throwable e_) {{ throw {PY}.sneaky(e_); }}", None)]


Program.Ctx = Ctx
