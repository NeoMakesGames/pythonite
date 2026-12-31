"""The class database: every class, field and method Pythonite can call.

PyTool.java dumps signatures to a text file; this module stores them in SQLite so
opening a project does not need to parse twenty thousand classes.
"""
from __future__ import annotations

import sqlite3
import zlib
from dataclasses import dataclass, field, replace
from pathlib import Path

PUBLIC, PRIVATE, PROTECTED, STATIC, FINAL = 1, 2, 4, 8, 16
VARARGS, INTERFACE, ABSTRACT, ENUM = 0x80, 0x200, 0x400, 0x4000

# ------------------------------------------------------------------ types


@dataclass(frozen=True)
class T:
    """A Java type. kind: prim | class | array | var | unknown | null | module"""
    kind: str
    name: str = ""
    args: tuple = ()

    def __str__(self):
        return show(self)

    @property
    def is_prim(self):
        return self.kind == "prim" and self.name != "void"

    @property
    def is_num(self):
        return self.kind == "prim" and self.name in NUM

    @property
    def is_ref(self):
        return self.kind in ("class", "array", "var", "null", "unknown")


NUM = ("byte", "short", "char", "int", "long", "float", "double")
PRIMS = {"Z": "boolean", "B": "byte", "C": "char", "S": "short", "I": "int", "J": "long", "F": "float", "D": "double", "V": "void"}
PRIM_CODES = {v: k for k, v in PRIMS.items()}
BOX = {"boolean": "java/lang/Boolean", "byte": "java/lang/Byte", "char": "java/lang/Character", "short": "java/lang/Short",
       "int": "java/lang/Integer", "long": "java/lang/Long", "float": "java/lang/Float", "double": "java/lang/Double", "void": "java/lang/Void"}
UNBOX = {v: k for k, v in BOX.items()}


def prim(n):
    return T("prim", n)


def cls(n, *args):
    return T("class", n, tuple(args))


BOOL, INT, LONG, FLOAT, DOUBLE, VOID, CHAR = map(prim, ("boolean", "int", "long", "float", "double", "void", "char"))
OBJECT, STRING = cls("java/lang/Object"), cls("java/lang/String")
UNKNOWN, NULL = T("unknown"), T("null")
LIST, MAP, SET = "java/util/List", "java/util/Map", "java/util/Set"


def box(t: T) -> T:
    return cls(BOX[t.name]) if t.kind == "prim" else t


def unbox(t: T) -> T:
    return prim(UNBOX[t.name]) if t.kind == "class" and t.name in UNBOX else t


def simple(name: str) -> str:
    return name.rsplit("/", 1)[-1].replace("$", ".")


def show(t: T) -> str:
    """How a type is written for people, using Python words where they exist."""
    if t.kind == "prim":
        return {"boolean": "bool", "double": "float", "void": "None"}.get(t.name, t.name)
    if t.kind == "class":
        n = {"java/lang/String": "str", LIST: "list", MAP: "dict", SET: "set", "java/lang/Integer": "int", "java/lang/Double": "float",
             "java/lang/Boolean": "bool", "java/lang/Object": "object"}.get(t.name, simple(t.name))
        return n + (f"[{', '.join(map(show, t.args))}]" if t.args else "")
    if t.kind == "array":
        return f"{show(t.args[0])}[]"
    if t.kind == "null":
        return "None"
    return t.name or "unknown"


def java(t: T, boxed=False) -> str:
    """How a type is written in Java source."""
    if t.kind == "prim":
        return java(box(t)) if boxed else t.name
    if t.kind == "class":
        n = t.name.replace("/", ".").replace("$", ".")
        if n.startswith("java.lang.") and n.count(".") == 2:
            n = n[10:]
        if t.args:
            n += "<" + ", ".join("?" if a.kind in ("unknown", "null") else java(a, True) for a in t.args) + ">"
        return n
    if t.kind == "array":
        return java(t.args[0]) + "[]"
    if t.kind == "var":
        return t.name
    return "Object"


def erase(t: T, bounds=None) -> T:
    if t.kind == "class":
        return T("class", t.name)
    if t.kind == "array":
        return T("array", "", (erase(t.args[0], bounds),))
    if t.kind == "var":
        return erase((bounds or {}).get(t.name, OBJECT), None)
    return t


def subst(t: T, m: dict) -> T:
    if t.kind == "var":
        return m.get(t.name, t)
    if t.args:
        return T(t.kind, t.name, tuple(subst(a, m) for a in t.args))
    return t


def descriptor(t: T) -> str:
    if t.kind == "prim":
        return PRIM_CODES[t.name]
    if t.kind == "array":
        return "[" + descriptor(t.args[0])
    return f"L{t.name if t.kind == 'class' else 'java/lang/Object'};"


# ------------------------------------------------------------------ signature parsing

class _P:
    def __init__(self, s):
        self.s, self.i = s, 0

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def type(self) -> T:
        c = self.s[self.i]
        self.i += 1
        if c in PRIMS:
            return prim(PRIMS[c])
        if c == "[":
            return T("array", "", (self.type(),))
        if c == "T":
            j = self.s.index(";", self.i)
            n, self.i = self.s[self.i:j], j + 1
            return T("var", n)
        assert c == "L", (self.s, self.i)
        name, args = "", ()
        while True:
            c = self.s[self.i]
            self.i += 1
            if c == ";":
                return T("class", name, args)
            if c == "<":
                a = []
                while self.peek() != ">":
                    if self.peek() == "*":
                        self.i += 1
                        a.append(UNKNOWN)
                    elif self.peek() in "+-":
                        self.i += 1
                        a.append(self.type())
                    else:
                        a.append(self.type())
                self.i += 1
                args = tuple(a)
            elif c == ".":
                name += "$"
                args = ()
            else:
                name += c

    def tparams(self):
        out = []
        if self.peek() == "<":
            self.i += 1
            while self.peek() != ">":
                j = self.s.index(":", self.i)
                n, self.i = self.s[self.i:j], j
                bounds = []
                while self.peek() == ":":
                    self.i += 1
                    if self.peek() == ":":
                        continue
                    bounds.append(self.type())
                out.append((n, bounds[0] if bounds else OBJECT))
            self.i += 1
        return tuple(out)


@dataclass
class Field:
    name: str
    flags: int
    type: T
    owner: str = ""

    @property
    def static(self):
        return bool(self.flags & STATIC)


@dataclass
class Method:
    name: str
    flags: int
    desc: str
    params: tuple
    ret: T
    tparams: tuple = ()
    names: tuple = ()
    throws: tuple = ()
    defaults: tuple = ()
    owner: str = ""
    java_name: str | None = None

    @property
    def static(self):
        return bool(self.flags & STATIC)

    @property
    def varargs(self):
        return bool(self.flags & VARARGS)


@dataclass
class ClassInfo:
    name: str
    flags: int = PUBLIC
    record: bool = False
    tparams: tuple = ()
    super: T | None = None
    ifaces: tuple = ()
    fields: dict = field(default_factory=dict)
    methods: dict = field(default_factory=dict)
    user: object = None

    @property
    def interface(self):
        return bool(self.flags & INTERFACE)


class Index:
    def __init__(self, path: Path | None):
        self.db = sqlite3.connect(str(path)) if path else sqlite3.connect(":memory:")
        self.dbs = [self.db]
        self.cache: dict[str, ClassInfo | None] = {}
        self._simple = None
        self.ids: dict = {}      # "item" -> every item id of the game
        try:
            self.ids = {k: frozenset(v.split()) for k, v in self.db.execute("select kind, names from ids")}
        except sqlite3.OperationalError:
            pass

    @staticmethod
    def build(tsv: Path, out: Path, ids: dict, facts: Path | None = None):
        tmp = out.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        db = sqlite3.connect(str(tmp))
        db.execute("create table c(name text primary key, body blob) without rowid")
        rows, cur = {}, None
        with open(tsv, encoding="utf-8", newline="\n") as f:
            for line in f:
                if line[0] == "C":
                    name = line.split("\t", 2)[1]
                    cur = rows.setdefault(name, [])
                    cur.clear()
                cur.append(line)
        db.executemany("insert into c values(?,?)", ((k, zlib.compress("".join(v).encode(), 6)) for k, v in rows.items()))
        db.execute("create table ids(kind text, names text)")
        db.executemany("insert into ids values(?,?)", ((k, " ".join(sorted(v))) for k, v in ids.items()))
        db.execute("create table facts(k text primary key, users text, own text, none text, value text, passed text) without rowid")
        if facts:
            with open(facts, encoding="utf-8", newline="\n") as f:
                db.executemany("insert or ignore into facts values(?,?,?,?,?,?)", ((a + "\t" + b, *more) for a, b, *more in (l.rstrip("\n").split("\t") for l in f)))
        db.commit()
        db.close()
        tmp.replace(out)

    def fact(self, cls: str, member: str):
        """What the game's code shows about a member; see explain.py."""
        for db in self.dbs:
            try:
                r = db.execute("select users, own, none, value, passed from facts where k=?", (f"{cls}\t{member}",)).fetchone()
            except sqlite3.OperationalError:
                continue
            if r:
                return r

    def attach(self, path: Path):
        """Adds the classes of another jar."""
        self.dbs.insert(0, sqlite3.connect(str(path)))
        self.cache.clear()
        self._simple = None

    def select(self, what, args=()):
        for db in self.dbs:
            yield from db.execute(what, args)

    def add(self, info: ClassInfo):
        self.cache[info.name] = info

    def names(self):
        for (n,) in self.select("select name from c"):
            yield n

    def package_exists(self, pkg: str) -> bool:
        lo = pkg + "/"
        return next(self.select("select 1 from c where name > ? and name < ? limit 1", (lo, pkg + "0")), None) is not None

    def package_classes(self, pkg: str):
        lo = pkg + "/"
        return [n for (n,) in self.select("select name from c where name > ? and name < ?", (lo, pkg + "0")) if "/" not in n[len(lo):] and "$" not in n]

    def by_simple_name(self, simple_name: str):
        if self._simple is None:
            self._simple = {}
            for n in self.names():
                self._simple.setdefault(n.rsplit("/", 1)[-1].rsplit("$", 1)[-1], []).append(n)
        return self._simple.get(simple_name, [])

    def get(self, name: str) -> ClassInfo | None:
        if name in self.cache:
            return self.cache[name]
        r = next(self.select("select body from c where name=?", (name,)), None)
        info = self._parse(zlib.decompress(r[0]).decode()) if r else None
        self.cache[name] = info
        return info

    def _parse(self, body: str) -> ClassInfo:
        info = None
        for line in body.splitlines():
            t = line.split("\t")
            if t[0] == "C":
                p = _P(t[4])
                tp = p.tparams()
                sup = p.type()
                ifs = []
                while p.peek():
                    ifs.append(p.type())
                info = ClassInfo(t[1], int(t[2]), t[3] == "1", tp, sup, tuple(ifs))
            elif t[0] == "F":
                info.fields[t[1]] = Field(t[1], int(t[2]), _P(t[3]).type(), info.name)
            elif t[0] == "M":
                p = _P(t[4])
                tp = p.tparams()
                p.i += 1
                ps = []
                while p.peek() != ")":
                    ps.append(p.type())
                p.i += 1
                ret = p.type()
                d = _P(t[3])
                d.i = 1
                dp = []
                while d.peek() != ")":
                    dp.append(d.type())
                names = tuple(t[5].split(",")) if t[5] else ()
                if len(dp) != len(ps):  # generic signature omits synthetic parameters
                    ps = dp
                defs = tuple(None if x == "\x02" else x for x in t[7].split("\x01")) if len(t) > 7 and t[7] else ()
                info.methods.setdefault(t[1], []).append(
                    Method(t[1], int(t[2]), t[3], tuple(ps), ret, tp, names, tuple(x for x in t[6].split(",") if x), defs, info.name))
        return info

    # -------------------------------------------------------------- hierarchy

    def supers(self, t: T):
        """Direct supertypes with type arguments filled in."""
        info = self.get(t.name)
        if not info:
            return []
        m = {n: (t.args[i] if i < len(t.args) else UNKNOWN) for i, (n, _) in enumerate(info.tparams)}
        out = [subst(s, m) for s in ((info.super,) if info.super else ()) + tuple(info.ifaces)]
        if info.interface and t.name != "java/lang/Object" and OBJECT not in out:
            out.append(OBJECT)
        return out

    def walk(self, t: T):
        """t and all its supertypes, nearest first."""
        seen, queue = set(), [t]
        last = None
        while queue:
            x = queue.pop(0)
            if x.name in seen:
                continue
            seen.add(x.name)
            if x.name == "java/lang/Object":
                last = x
                continue
            yield x
            queue.extend(self.supers(x))
        yield last or OBJECT

    def as_super(self, t: T, name: str) -> T | None:
        if t.kind != "class":
            return None
        for x in self.walk(t):
            if x.name == name:
                return x
        return None

    def is_sub(self, a: T, name: str) -> bool:
        return self.as_super(a, name) is not None

    def find_field(self, t: T, name: str) -> tuple[Field, T] | None:
        for x in self.walk(t):
            info = self.get(x.name)
            if info and name in info.fields:
                f = info.fields[name]
                m = {n: (x.args[i] if i < len(x.args) else UNKNOWN) for i, (n, _) in enumerate(info.tparams)}
                return f, subst(f.type, m)
        return None

    def find_methods(self, t: T, name: str) -> list[Method]:
        """All methods called `name`, most specific first, with class type arguments filled in."""
        out, seen = [], set()
        for x in self.walk(t):
            info = self.get(x.name)
            if not info:
                continue
            m = {n: (x.args[i] if i < len(x.args) else UNKNOWN) for i, (n, _) in enumerate(info.tparams)}
            for me in info.methods.get(name, ()):
                if me.static and info.interface and x is not t:
                    continue
                # A generic parent method erases differently, so compare the filled-in parameters.
                mm = {} if me.static else {k: v for k, v in m.items() if k not in {a for a, _ in me.tparams}}
                ps = tuple(subst(p, mm) for p in me.params)
                key = tuple(erase(p) for p in ps)
                if key in seen:
                    continue
                seen.add(key)
                out.append(replace(me, params=ps, ret=subst(me.ret, mm)) if mm else me)
        return out

    def member_names(self, t: T):
        out = set()
        for x in self.walk(t):
            info = self.get(x.name)
            if info:
                out.update(info.fields)
                out.update(info.methods)
        return out

    def functional(self, t: T) -> Method | None:
        """The single abstract method of a functional interface."""
        if t.kind != "class":
            return None
        info = self.get(t.name)
        if not info or not info.interface:
            return None
        found = {}
        concrete = set()
        for x in self.walk(t):
            i = self.get(x.name)
            if not i:
                continue
            m = {n: (x.args[k] if k < len(x.args) else UNKNOWN) for k, (n, _) in enumerate(i.tparams)}
            for name, ms in i.methods.items():
                for me in ms:
                    ps = tuple(subst(p, m) for p in me.params)
                    key = (name, tuple(erase(p) for p in ps))
                    if x.name == "java/lang/Object":
                        found.pop(key, None)
                    elif me.flags & ABSTRACT:
                        if key not in concrete:
                            found.setdefault(key, replace(me, params=ps, ret=subst(me.ret, m)))
                    elif not me.static:
                        concrete.add(key)
        return next(iter(found.values())) if len(found) == 1 else None
