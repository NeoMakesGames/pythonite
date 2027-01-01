"""The whole mod while it is being compiled: files, functions, classes and their types."""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import names as N
from .errors import CompileError, CompileErrors, suggest
from .versioned import decide
from .index import (ABSTRACT, BOOL, DOUBLE, ENUM, FINAL, INT, INTERFACE, LIST, LONG, MAP, NULL, OBJECT, PRIVATE, PROTECTED, PUBLIC, SET,
                    STATIC, STRING, VOID, FLOAT, ClassInfo, Field, Index, Method, T, box, cls, erase, show, simple)

RT = N.RT
TASK = RT + "Task"


@dataclass
class E:
    """A compiled expression."""
    code: str
    type: T
    kind: str = "value"      # value | class | func | builtin | module | pkg | super | mod | decl | from
    data: object = None
    const: object = None
    simple: bool = False      # safe to evaluate twice

    def p(self):
        """Code wrapped so that `.x` can follow it."""
        c = self.code
        if re.fullmatch(r"[\w.$\x03\x04:]+", c) and not c[:1].isdigit() or is_call(c):
            return c
        return c if c.startswith("(") and c.endswith(")") and balanced(c[1:-1]) else f"({c})"


def camel(n: str) -> str:
    if "_" not in n.strip("_"):
        return n
    parts = n.split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def ident(n: str) -> str:
    return n + "_" if n in N.JAVA_KEYWORDS or n == "_" else n


def q(s: str) -> str:
    """A Java string literal."""
    out = []
    for c in s:
        if c in '"\\':
            out.append("\\" + c)
        elif c in "\n\r\t":
            out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[c])
        elif 32 <= ord(c) < 127:
            out.append(c)
        else:
            b = c.encode("utf-16-be")
            out.extend(f"\\u{b[i]:02x}{b[i + 1]:02x}" for i in range(0, len(b), 2))
    return '"' + "".join(out) + '"'


def scan(s):
    """Yields (index, char, depth) outside string literals."""
    d, i, instr = 0, 0, False
    while i < len(s):
        c = s[i]
        if instr:
            if c == "\\":
                i += 1
            elif c == '"':
                instr = False
        elif c == '"':
            instr = True
        else:
            if c in ")}]":
                d -= 1
            yield i, c, d
            if c in "({[":
                d += 1
        i += 1


def balanced(s) -> bool:
    d = 0
    for _, c, d in scan(s):
        if d < 0:
            return False
        if c in "({[":
            d += 1
    return d == 0


def is_call(c: str) -> bool:
    """Is this Java expression a call or `new`, so it can stand alone as a statement?"""
    if not c.endswith(")"):
        return False
    top, start = [], None
    for i, ch, d in scan(c):
        if d == 0:
            if ch in "({[":
                start = i
                top.append("#" if i else "")
            elif ch not in ")}]":
                top.append(ch)
    if not start or not re.search(r"[\w>\x04]$", c[:start]):
        return False
    t = "".join(top)
    while re.search(r"<[^<>]*>", t):
        t = re.sub(r"<[^<>]*>", "", t)
    t = re.sub(r"\bnew ", "", t)
    return not re.search(r"[+\-*/%?&|=!~<>]|\sinstanceof\s|^\s*\d", t) and " " not in t.strip()


def strip(c):
    return c[1:-1] if c.startswith("(") and c.endswith(")") and balanced(c[1:-1]) else c


def wrap(c):
    return c if strip(c) != c or re.fullmatch(r"[\w.\x03\x04:]+", c) or is_call(c) else f"({c})"


def inline(lines):
    """Lines of code inside an expression; \x01..\x02 carries the Python line number."""
    return "".join(f"\n\x01{ln or ''}\x02{'    ' * (i + 1)}{t}" for i, t, ln in lines) + "\n\x01\x02"


def zero(t: T):
    return {"boolean": "false", "double": "0.0", "float": "0f", "long": "0L"}.get(t.name, "0") if t.kind == "prim" else "null"


def empty(t: T):
    """The value a stored value starts with when it was given none: 0, False, "", or a new list or dict.
    None for other types, which can be None."""
    if t.name in (LIST, MAP):
        return f"new java.util.{'ArrayList' if t.name == LIST else 'LinkedHashMap'}<>()"
    return {"java/lang/Integer": "0", "java/lang/Long": "0L", "java/lang/Double": "0.0", "java/lang/Float": "0f",
            "java/lang/Boolean": "false", "java/lang/String": '""'}.get(t.name)


def optional(ann) -> bool:
    """Whether a type hint allows None: `X | None`, `Optional[X]`, also inside saved[...]."""
    if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
        try:
            ann = ast.parse(ann.value, mode="eval").body
        except SyntaxError:
            return False
    if isinstance(ann, ast.BinOp):
        return any(isinstance(x, ast.Constant) and x.value is None or optional(x) for x in (ann.left, ann.right))
    if isinstance(ann, ast.Subscript):
        name = getattr(ann.value, "id", getattr(ann.value, "attr", ""))
        return name == "Optional" or name == "saved" and optional(ann.slice)
    return False


def widen_local(t: T) -> T:
    return DOUBLE if t == FLOAT else INT if t.kind == "prim" and t.name in ("byte", "short") else t


def erase_var(t, m):
    return erase(t, dict(m.tparams)) if t.kind == "var" else t


def has_vars(t: T) -> bool:
    return t.kind == "var" or any(has_vars(a) for a in t.args)


def is_self_attr(t, me):
    return isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == me


def own_nodes(fn):
    """All nodes of a function except those in nested functions."""
    stack = list(fn.body)
    while stack:
        n = stack.pop(0)
        yield n
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack = list(ast.iter_child_nodes(n)) + stack


def returns_value(fn) -> bool:
    return any(isinstance(n, ast.Return) and n.value is not None for n in own_nodes(fn))


def sig(m: Method, skip=0) -> str:
    from .helpers import snake
    n = snake(m.name) if m.name != "<init>" else simple(m.owner)
    names = [snake(x) for x in m.names] or [f"arg{i}" for i in range(len(m.params))]
    ps = [f"{a}: {show(p)}" + (" (optional)" if m.defaults and i < len(m.defaults) and m.defaults[i] is not None else "")
          for i, (a, p) in enumerate(zip(names, m.params))][skip:]
    r = m.ret
    return f"{n}({', '.join(ps)})" + (f" -> {show(r)}" if r is not None and r != VOID else "")


def listing(ms, skip=0):
    return "\n".join("        " + s for s in dict.fromkeys(sig(m, skip) for m in ms[:8]))


# ----------------------------------------------------------------------

@dataclass
class Func:
    name: str
    node: ast.AST
    module: "Module"
    owner: "UClass | None" = None
    jname: str = ""
    params: list = None              # [(name, T, default node or None)]
    static: bool = False
    is_async: bool = False
    override: Method | None = None
    hint_params: list | None = None  # types given by the handler this function is used for
    code: list | None = None
    ret: T | None = None
    busy: bool = False
    uses: list = field(default_factory=list)
    python: bool = False
    remote: str | None = None

    @property
    def key(self):
        return self.module.name, self.jname


class UMethod(Method):
    """A method written in Python; its return type is worked out when somebody asks."""
    def __init__(self, func, prog, **kw):
        self.func, self.prog = func, prog
        super().__init__(ret=None, **kw)

    @property
    def ret(self):
        return self.prog.return_type(self.func)

    @ret.setter
    def ret(self, v):
        pass


@dataclass
class UClass:
    name: str
    node: ast.ClassDef
    module: "Module"
    info: ClassInfo = None
    funcs: dict = field(default_factory=dict)
    fields: dict = field(default_factory=dict)     # name -> (T, value node or None, static, saved)
    init: Func | None = None
    dataclass: bool = False
    enum: list | None = None
    ready: bool = False
    value: E | None = None                          # what the class name means when used as a value
    extra: list = field(default_factory=list)       # generated Java members
    ctor: str | None = None                         # generated constructor when there is no __init__
    config: bool = False
    shown: bool = False                             # a block entity that players see: its saved fields are sent to them
    goals: list = field(default_factory=list)       # @mod.goal methods: (func, the decorator, func that says when)
    uses: list = field(default_factory=list)
    nullable: set = field(default_factory=set)      # saved fields typed `| None`, which start as None

    @property
    def jname(self):
        return f"{self.module.pkg}/{self.name}"


@dataclass
class Global:
    name: str
    node: ast.AST
    module: "Module"
    type: T | None = None
    jname: str = ""
    busy: bool = False
    e: E | None = None          # a fixed value, for names that are not variables


class Module:
    def __init__(self, prog, name: str, path: Path, src: str):
        self.prog, self.name, self.path, self.src = prog, name, path, src
        try:
            self.tree = decide(ast.parse(src, str(path)), prog.minecraft, prog.patches)
        except SyntaxError as e:
            err = CompileError(f"Python syntax error: {e.msg}")
            err.line, err.col, err.path = e.lineno, (e.offset or 1) - 1, path
            raise CompileErrors([err])
        except CompileError as e:
            e.path = path
            raise CompileErrors([e])
        self.pkg = f"pythonite/mods/{prog.modid.replace('-', '_')}/" + "/".join(ident(p) for p in name.split("."))
        self.names: dict[str, E] = {}
        self.funcs: dict[str, Func] = {}
        self.classes: dict[str, UClass] = {}
        self.globals: dict[str, Global] = {}
        self.is_mod: set[str] = set()
        self.used_names = {"init"}

    def unique(self, n):
        n = k = ident(n)
        i = 1
        while k in self.used_names:
            i += 1
            k = f"{n}{i}"
        self.used_names.add(k)
        return k


def assigned(node, name) -> bool:
    return any(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store) for n in ast.walk(node))


class Program:
    Ctx = Body = None        # filled in by exprs.py and stmts.py
    decls = None

    def __init__(self, index: Index, modid: str, minecraft: str, patches=False):
        self.patches = patches          # is this jar for all patches of a line?
        self.index, self.modid, self.minecraft = index, modid, minecraft
        self.modules: dict[str, Module] = {}
        self.errors: list[CompileError] = []
        self.wideners: set[str] = set()
        self.ext: dict[str, list[Method]] = {}
        for c in N.EXT_CLASSES:
            info = index.get(RT + c)
            for ms in info.methods.values() if info else ():
                for m in ms:
                    if m.static and m.params and m.flags & PUBLIC:
                        self.ext.setdefault(m.name, []).append(m)

    def report(self, e: CompileError, module: Module, node=None):
        if node is not None:
            e.at(node)
        e.path = e.path or module.path
        if not any((x.path, x.line, x.message) == (e.path, e.line, e.message) for x in self.errors):
            self.errors.append(e)

    # ------------------------------------------------------------------ types

    def ann(self, node, mod: Module) -> T:
        """The type a type hint stands for."""
        if isinstance(node, ast.Constant):
            if node.value is None:
                return VOID
            if isinstance(node.value, str):
                try:
                    inner = ast.parse(node.value, mode="eval").body
                except SyntaxError:
                    raise CompileError(f"{node.value!r} is not a type", node)
                for x in ast.walk(inner):
                    ast.copy_location(x, node)
                return self.ann(inner, mod)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            sides = [x for x in (node.left, node.right) if not (isinstance(x, ast.Constant) and x.value is None)]
            if len(sides) == 1:
                return box(self.ann(sides[0], mod))
            raise CompileError("a variable can have one type, or that type `| None`", node, "use a shared parent type, such as Entity")
        if isinstance(node, ast.Subscript):
            args = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
            name = getattr(node.value, "id", getattr(node.value, "attr", ""))
            if name == "Optional":
                return box(self.ann(args[0], mod))
            if name in ("saved", "ClassVar"):
                return self.ann(args[0], mod)
            if name == "Callable":
                if len(args) != 2 or not isinstance(args[0], ast.List):
                    raise CompileError("write Callable[[argument types], return type]", node)
                ps, r = [box(self.ann(a, mod)) for a in args[0].elts], self.ann(args[1], mod)
                if len(ps) > 4:
                    raise CompileError("Callable supports up to 4 arguments", node)
                return cls(f"{RT}Fn$A{len(ps)}", *ps) if r == VOID else cls(f"{RT}Fn$F{len(ps)}", *ps, box(r))
            if name in ("tuple", "Tuple"):
                if not 2 <= len(args) <= 4:
                    raise CompileError("tuples can have 2 to 4 values", node, "use a class with @dataclass for more")
                return cls(f"{RT}Py$T{len(args)}", *(box(self.ann(a, mod)) for a in args))
            base = self.ann(node.value, mod)
            return T("class", base.name, tuple(box(self.ann(a, mod)) for a in args))
        if isinstance(node, ast.Name):
            n = node.id
            if n in mod.names and mod.names[n].kind == "class":
                return T("class", mod.names[n].data)
            if n in mod.names and mod.names[n].kind == "from":
                m2, nm = mod.names[n].data
                if nm in m2.classes:
                    return T("class", m2.classes[nm].jname)
            if n in mod.classes:
                return T("class", mod.classes[n].jname)
            b = {"int": INT, "float": DOUBLE, "str": STRING, "bool": BOOL, "long": LONG, "object": OBJECT, "Any": OBJECT, "list": cls(LIST),
                 "dict": cls(MAP), "set": cls(SET), "List": cls(LIST), "Dict": cls(MAP), "Set": cls(SET), "Iterable": cls("java/lang/Iterable")}
            if n in b:
                return b[n]
            if n == "tuple":
                raise CompileError("say what is inside the tuple", node, "for example tuple[int, int]")
            raise CompileError(f"unknown type `{n}`", node, self.import_hint(n) or suggest(n, [*b, *mod.names, *mod.classes]))
        if isinstance(node, ast.Attribute):
            e = self.Ctx(self, mod).expr(node)
            if e.kind == "class":
                return T("class", e.data)
        raise CompileError("this is not a type", node)

    def import_hint(self, name):
        if name in N.TYPES or name in N.FUNCTIONS or name in N.SPECIAL:
            return f"add `from pythonite import {name}` at the top (or `from pythonite import *`)"
        good = ("net/minecraft/", "net/fabricmc/fabric/api/", "com/mojang/", "org/joml/", "java/util/", "java/lang/", "java/io/", "java/nio/")
        found = [x for x in self.index.by_simple_name(name) if x.startswith(good)]
        found.sort(key=lambda x: (3 if x.startswith("java/") else 2 if "$" in x else 0 if x.startswith("net/minecraft") else 1, len(x)))
        if found:
            pkg, _, c = found[0].rpartition("/")
            return f"add `from {pkg.replace('/', '.')} import {c.split('$')[0]}` at the top" + (f", then use {c.replace('$', '.')}" if "$" in c else "")
        return None

    # ------------------------------------------------------------------ functions

    def signature(self, f: Func):
        if f.params is not None:
            return f.params
        a = f.node.args
        if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs:
            raise CompileError("*args, **kwargs and keyword-only parameters are not supported", f.node, "list each parameter, with a default value if it is optional")
        args = list(a.args)
        if f.owner and not f.static:
            if not args:
                raise CompileError(f"`{f.name}` needs `self` as its first parameter", f.node)
            args = args[1:]
        ds = [None] * len(a.args) + list(a.defaults)
        ds = ds[len(ds) - len(args):] if args else []
        out = []
        for i, (x, d) in enumerate(zip(args, ds)):
            base = f.override.params[i] if f.override is not None and i < len(f.override.params) else None
            if x.annotation is not None:
                t = self.ann(x.annotation, f.module)
                if base is not None and (base.kind == "prim" or t.kind == "prim"):
                    t = base
                known = erase_var(base, f.override) if base is not None else f.hint_params[i] if f.hint_params and i < len(f.hint_params) else None
                if known is not None and known != t and known.kind == t.kind == "class" and self.index.is_sub(known, t.name) and not assigned(f.node, x.arg):
                    t = known       # `player: Player` on a server function is still a ServerPlayer
            elif base is not None:
                t = erase_var(base, f.override)
            elif f.hint_params and i < len(f.hint_params) and f.hint_params[i] is not None:
                t = f.hint_params[i]
            elif d is not None:
                t = widen_local(self.Ctx(self, f.module).expr(d).type)
                if t == NULL or t.kind == "unknown":
                    raise CompileError(f"parameter `{x.arg}` needs a type hint", x, f"for example `{x.arg}: Player | None = None`")
            elif x.arg in N.USUAL:
                t = cls(N.TYPES[N.USUAL[x.arg]])
            else:
                raise CompileError(f"parameter `{x.arg}` needs a type hint", x, f"for example `{x.arg}: int` or `{x.arg}: Player`")
            out.append((x.arg, t, d))
        f.params = out
        return out

    def return_type(self, f: Func) -> T:
        if f.ret is None:
            if f.node.returns is not None:
                r = self.ann(f.node.returns, f.module)
                f.ret = cls(TASK, box(r) if r != VOID else OBJECT) if f.is_async else r
            elif f.override is not None and not f.is_async:
                f.ret = erase_var(f.override.ret, f.override)
            elif not returns_value(f.node):
                f.ret = cls(TASK, OBJECT) if f.is_async else VOID
            elif f.busy:
                raise CompileError(f"`{f.name}` calls itself, so it needs a return type", f.node, f"write def {f.name}(...) -> int:")
            else:
                self.compile_func(f)
                f.ret = f.ret or VOID
        return f.ret

    def compile_func(self, f: Func):
        if f.code is None and not f.busy:
            f.busy = True
            try:
                f.code = self.Body(self, f.module, f, self.signature(f)).compile()
            finally:
                f.busy = False

    # ------------------------------------------------------------------ classes

    def prepare_class(self, c: UClass):
        """Fills in a user class's ClassInfo: parents, methods and fields."""
        if not c.ready:
            c.ready = True
            try:
                self.fill_class(c)
            except CompileError as e:       # told now, because nothing asks for this class a second time
                self.report(e, c.module, c.node)
                raise

    def fill_class(self, c: UClass):
        mod, node, info = c.module, c.node, c.info
        sup, ifs = OBJECT, []
        for b in node.bases:
            if isinstance(b, ast.Name) and b.id == "Enum" and "Enum" not in mod.names:
                c.enum = []
                continue
            t = self.ann(b, mod)
            if t.name == N.TYPES["Entity"] and any(isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "entity" for d in node.decorator_list):
                t = cls(RT + "EasyEntity")      # fills in what every entity needs, and can be drawn
            if t.name == N.TYPES["Projectile"] and any(isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "entity" for d in node.decorator_list):
                t = cls(RT + "EasyProjectile")
            bi = self.index.get(t.name)
            if bi and bi.user:
                self.prepare_class(bi.user)
            if bi and bi.interface:
                ifs.append(t)
            elif sup != OBJECT:
                raise CompileError("a class can extend only one class (and any number of interfaces)", b)
            else:
                sup = t
                if bi and bi.flags & FINAL and not bi.user:
                    self.widen_class(t.name, "extendable", b)
        drawn = RT + "Pen$Drawn"
        if any(isinstance(x, ast.FunctionDef) and x.name == "draw" for x in node.body) and any(self.index.is_sub(sup, x) for x in (N.TYPES["Entity"], N.TYPES["BlockEntity"])) and not self.index.is_sub(sup, drawn):
            ifs.append(cls(drawn))
        info.super, info.ifaces = sup, tuple(ifs)
        c.dataclass = c.dataclass or any(getattr(d, "id", getattr(getattr(d, "func", None), "id", "")) == "dataclass" for d in node.decorator_list)
        me = T("class", c.jname)
        if c.enum is not None:
            info.super = cls("java/lang/Enum", me)
            info.flags |= ENUM
            info.methods["values"] = [Method("values", PUBLIC | STATIC, "", (), T("array", "", (me,)), owner=c.jname)]
        if self.index.is_sub(me, "net/minecraft/world/level/block/entity/BlockEntity"):      # filled in by mod.block(entity=...)
            info.fields["TYPE"] = Field("TYPE", PUBLIC | STATIC, cls("net/minecraft/world/level/block/entity/BlockEntityType", me), c.jname)
        ctx = self.Ctx(self, mod)
        for s in node.body:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.add_method(c, s)
            elif isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
                k = getattr(getattr(s.annotation, "value", None), "id", "")
                self.add_field(c, s.target.id, self.ann(s.annotation, mod), s.value, k == "ClassVar" or c.config, k == "saved", s)
            elif isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
                n = s.targets[0].id
                if c.enum is not None:
                    c.enum.append((n, s.value))
                    info.fields[n] = Field(n, PUBLIC | STATIC | FINAL, me, c.jname)
                    continue
                ft = widen_local(ctx.value(s.value).type)
                if ft == NULL or any(a.kind == "unknown" for a in ft.args):
                    raise CompileError(f"`{n}` needs a type hint", s, f"for example `{n}: Player | None = None` or `{n}: list[str] = []`")
                self.add_field(c, n, ft, s.value, c.config or n.isupper(), False, s)
            elif isinstance(s, ast.Pass) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
                pass
            else:
                raise CompileError("only methods and fields can be written directly in a class", s)
        for s in node.body:       # a Storage with no size would be None, and crash the game when the block is placed
            if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and s.value is None and not c.init:
                t, _, static, saved = c.fields[s.target.id]
                if saved and not static and t.name == RT + "Storage" and s.target.id not in c.nullable:
                    raise CompileError("say how many slots it has", s, f"for example `{s.target.id}: saved[Storage] = Storage(27)`")
        if c.enum:
            vt = {widen_local(ctx.value(v).type) for _, v in c.enum}
            info.fields["value"] = Field("value", PUBLIC, vt.pop() if len(vt) == 1 else OBJECT, c.jname)
        for f in ([c.init] if c.init else []) + list(c.funcs.values()):
            if f.static or not f.node.args.args:
                continue
            slf = f.node.args.args[0].arg
            for x in own_nodes(f.node):
                if isinstance(x, ast.AnnAssign) and is_self_attr(x.target, slf) and x.target.attr not in c.fields:
                    self.add_field(c, x.target.attr, self.ann(x.annotation, mod), None, False, getattr(getattr(x.annotation, "value", None), "id", "") == "saved", x)
        cons = Method("<init>", PUBLIC, "", (), VOID, owner=c.jname)
        si = self.index.get(sup.name)
        for f in ([c.init] if c.init else []) + list(c.funcs.values()):     # self.x = ... makes a field
            slf = f.node.args.args[0].arg if f.node.args.args and not f.static else None
            if any(isinstance(x, ast.Assign) and any(is_self_attr(t, slf) and t.attr not in c.fields and not self.index.find_field(me, t.attr) for t in x.targets) for x in own_nodes(f.node)):
                keep, f.ret = f.ret, None
                self.Body(self, mod, f, self.signature(f), probing=True).compile()
                f.ret = keep
        if c.init:
            pass
        elif c.dataclass:
            fs = [(n, v) for n, v in c.fields.items() if not v[2]]
            info.methods["<init>"] = [replace(cons, params=tuple(v[0] for _, v in fs), names=tuple(n for n, _ in fs),
                                              defaults=tuple(None if v[1] is None else ("node", v[1], mod) for _, v in fs))]
        elif c.enum is None:
            cs = [m for m in si.methods.get("<init>", []) if not m.flags & PRIVATE] if si else []
            info.methods["<init>"] = [replace(m, owner=c.jname, flags=PUBLIC | m.flags & 0x80) for m in cs] or [cons]

    def add_method(self, c: UClass, s):
        mod, info = c.module, c.info
        deco = {d.id for d in s.decorator_list if isinstance(d, ast.Name)}
        goals = [d for d in s.decorator_list if self.decls and self.decls.mod_part(mod, d)[0] == "goal"]
        bad = [d for d in s.decorator_list if d not in goals and not (isinstance(d, ast.Name) and d.id in ("staticmethod", "property", "override"))]
        if bad:
            raise CompileError("this decorator is not supported on methods", bad[0])
        f = Func(s.name, s, mod, c, static="staticmethod" in deco, is_async=isinstance(s, ast.AsyncFunctionDef))
        if s.name == "__init__":
            f.jname, c.init = "<init>", f
            si, n = self.index.get(info.super.name), len(s.args.args) - 1
            like = [m for m in si.methods.get("<init>", []) if len(m.params) == n and not m.flags & PRIVATE] if si else []
            if len(like) == 1:
                f.hint_params = [erase_var(p, like[0]) for p in like[0].params]
            ps = self.signature(f)
            info.methods["<init>"] = [Method("<init>", PUBLIC, "", tuple(p[1] for p in ps), VOID, names=tuple(p[0] for p in ps), defaults=mdefaults(f), owner=c.jname)]
            return
        jn = {"__str__": "toString", "__eq__": "equals", "__hash__": "hashCode"}.get(s.name, s.name)
        if not f.static:
            f.override = self.find_override(c, jn, len(s.args.args) - 1, s)
        if f.override is not None:
            jn = f.override.name
        f.jname = ident(jn)
        key = s.name if s.name not in c.funcs else f"{s.name}/{len(s.args.args)}"
        c.funcs[key] = f
        ps = self.signature(f)
        m = UMethod(f, self, name=f.jname, flags=PUBLIC | (STATIC if f.static else 0), desc="", params=tuple(p[1] for p in ps),
                    names=tuple(p[0] for p in ps), defaults=mdefaults(f), owner=c.jname)
        for k in dict.fromkeys((f.jname, s.name)):
            info.methods.setdefault(k, []).append(m)
        if goals:
            self.add_goal(c, f, goals)

    def add_goal(self, c: UClass, f: Func, decorators):
        """Remembers a @mod.goal method. Its when= becomes a method of its own, which says True or False."""
        if len(decorators) > 1:
            raise CompileError("a method can be only one goal", decorators[1])
        d, s = decorators[0], f.node
        if f.static or len(s.args.args) != 1:
            raise CompileError("a goal takes only `self`", s, f"write def {s.name}(self):   and use self.target and other things of the creature")
        check = None
        fn = when_function(s.name, d, "self", method=True)
        if fn is not None:
            self.add_method(c, fn)
            check = c.funcs[fn.name]
        c.goals.append((f, d, check))

    def add_field(self, c, n, t, value, static, saved, node):
        old = self.index.find_field(c.info.super, n) if c.info.super else None
        if old and old[0].flags & (PUBLIC | PROTECTED) and not old[0].static and not static:
            raise CompileError(f"`{n}` already exists in {simple(old[0].owner)}", node, f"choose another name, or set the existing one in __init__ with self.{n} = ...")
        c.fields[n] = (t, value, static, saved)
        if saved and optional(node.annotation):
            c.nullable.add(n)
        c.info.fields[n] = Field(n, PUBLIC | (STATIC if static else 0), t, c.jname)

    def find_override(self, c, name, n, node):
        """The parent method that a method replaces, if there is one."""
        near = None
        for cand in dict.fromkeys((name, camel(name))):
            ms = [m for s in (c.info.super, *c.info.ifaces) for m in self.index.find_methods(s, cand) if not m.static and not m.flags & PRIVATE]
            hit = [m for m in ms if len(m.params) == n]
            if len(hit) > 1:
                anns = node.args.args[1:]
                hit = [m for m in hit if all(a.annotation is None or erase(box(self.ann(a.annotation, c.module))).name == erase(box(p)).name for a, p in zip(anns, m.params))] or hit
                if len({tuple(map(erase, m.params)) for m in hit}) > 1:
                    raise CompileError(f"there are {len(hit)} versions of `{cand}` with {n} parameters", node, "add type hints to pick one:\n" + listing(hit))
            if hit:
                m = hit[0]
                if not self.index.get(m.owner).user:
                    if m.flags & FINAL:
                        self.wideners.add(f"extendable method {m.owner} {m.name} {m.desc}")
                    elif not m.flags & (PUBLIC | PROTECTED):
                        self.wideners.add(f"accessible method {m.owner} {m.name} {m.desc}")
                return m
            near = near or ms
        if near and (camel(name) != name or any(m.flags & ABSTRACT for m in near)):
            raise CompileError(f"`{near[0].name}` in {simple(near[0].owner)} has different parameters", node, "after self, it is:\n" + listing(near) + ("\n        To draw, write `def draw(self, gui)` instead. It is the same in every Minecraft version." if near[0].name == "extractRenderState" and self.index.is_sub(c.info.super, N.TYPES["Screen"]) else ""))
        return None

    def widen_class(self, name, how, node):
        if name.startswith(("java/", "javax/")):
            raise CompileError(f"{simple(name)} can't be changed; it belongs to Java itself", node)
        self.wideners.add(f"{how} class {name}")


def when_function(name, d, me, method):
    """The when= of @mod.goal as a function of its own, which says True or False. `me` is what the creature is called in it."""
    when = next((k.value for k in d.keywords if k.arg == "when"), None) if isinstance(d, ast.Call) else None
    if when is None or isinstance(when, ast.Constant) and when.value is None:
        return None
    if isinstance(when, ast.Lambda) and len(when.args.args) == 1:
        me, test = when.args.args[0].arg, when.body
    elif isinstance(when, ast.Name):
        f = ast.Attribute(ast.Name(me, ast.Load()), when.id, ast.Load()) if method else ast.Name(when.id, ast.Load())
        test = ast.Call(f, [] if method else [ast.Name(me, ast.Load())], [])
    else:
        raise CompileError("`when` is a lambda or the name of a " + ("method" if method else "function"), when, f"for example when=lambda {me}: {me}.target is not None")
    fn = ast.parse(f"def {name}_when({me}) -> bool:\n return True if x else False").body[0]
    for x in ast.walk(fn):
        ast.copy_location(x, when)
    if isinstance(when, ast.Name):
        for x in ast.walk(test):
            ast.copy_location(x, when)
    fn.body[0].value.test = test
    return fn


def mdefaults(f):
    return tuple(None if d is None else ("node", d, f.module) for _, _, d in f.params)
