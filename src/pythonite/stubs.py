"""Writes .pyi files, so editors can complete and explain Minecraft's classes with Python names."""
from __future__ import annotations

import ast
import keyword
import re
import shutil
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import names as N
from .explain import Note, Notes, docstring
from .helpers import CONVERTS, default, fits, helpers, snake
from .index import INTERFACE, LIST, MAP, OBJECT, PROTECTED, PUBLIC, SET, STRING, T, ClassInfo, Index, cls, simple

ROOTS = ("net/minecraft/", "net/fabricmc/fabric/api/", "net/fabricmc/loader/api/", "com/mojang/", "org/joml/", "org/slf4j/", "org/spongepowered/asm/mixin/injection/callback/", "com/llamalad7/mixinextras/injector/wrapoperation/", "java/util/", "java/lang/", "java/io/", "java/nio/", "java/time/")
SKIP = ("java/lang/foreign", "java/lang/classfile", "java/lang/constant", "java/lang/invoke", "java/lang/module", "java/lang/runtime")
IDS = {N.MC + "world/item/Item": "ItemId", N.MC + "world/level/ItemLike": "ItemId", N.MC + "world/item/ItemStack": "ItemId", N.MC + "world/level/block/Block": "BlockId",
       N.MC + "world/level/block/state/BlockState": "BlockId", N.MC + "world/entity/EntityType": "EntityId", N.MC + "world/effect/MobEffect": "EffectId",
       N.MC + "world/entity/ai/attributes/Attribute": "AttributeId", N.MC + "core/particles/ParticleOptions": "ParticleId"}
WORDS = {"int", "float", "bool", "str", "list", "dict", "set", "type", "object", "tuple"}
PRIMS = {"boolean": "bool", "double": "float", "float": "float", "void": "None", "char": "str"}
SIMPLE = {STRING.name: "str", "java/lang/CharSequence": "str", LIST: "list", MAP: "dict", SET: "set", "java/util/ArrayList": "list", "java/lang/Integer": "int", "java/lang/Long": "int",
          "java/lang/Double": "float", "java/lang/Float": "float", "java/lang/Boolean": "bool", "java/lang/Object": "object", "java/lang/Void": "None", "java/lang/Class": "type",
          "java/lang/Runnable": "_t.Callable[[], object]", "java/lang/Number": "float"}


def dotted(name: str) -> str:
    return name.replace("/", ".").replace("$", ".")


class Writer:
    def __init__(self, ix: Index):
        self.ix, self.used, self.notes = ix, set(), Notes(ix)
        self.known = {n for n in ix.names() if n.startswith(ROOTS) and not n.startswith(SKIP) and not any(keyword.iskeyword(p) or p[:1].isdigit() for p in dotted(n).split("."))}
        self.helpers: dict[str, list] = {}
        for h in helpers(ix):
            if h.on.kind == "class":
                self.helpers.setdefault(h.on.name, []).append(h)
        self.funcs: dict = {}
        self.hidden, self.vars = set(), set()
        self.spawns = self.creatures()

    def word(self, name):
        """A built-in type, written so that a member with the same name (there are methods called `set`) doesn't hide it."""
        return f"_b.{name}" if name in self.hidden else name

    def type(self, t: T, param=False, tv=None) -> str:
        """tv: the type variables that can be used here, with the names they have in the file."""
        tv = tv or {}
        if t.kind == "prim":
            n = PRIMS.get(t.name, "int")
            return n if n == "None" else self.word(n)
        if t.kind == "array":
            return f"{self.word('list')}[{self.type(t.args[0], False, tv)}]"
        if t.kind == "var":
            return tv.get(t.name, "_t.Any")
        if t.kind != "class":
            return "_t.Any"
        if t.name in SIMPLE:
            s, n = SIMPLE[t.name], {LIST: 1, "java/util/ArrayList": 1, MAP: 2, SET: 1, "java/lang/Class": 1}.get(t.name, 0)
            s = self.word(s)
            return f"{s}[{', '.join(self.type(a, False, tv) for a in t.args)}]" if n and len(t.args) == n else s
        if t.name not in self.known and not t.name.startswith(N.RT + "Fn$"):
            return "_t.Any"
        plain = t.name.startswith(("java/util/function/", N.RT))
        if param and (plain or t.name not in CONVERTS and t.name != N.MC + "core/Holder") and (f := self.functional(t)):
            call = f"_t.Callable[[{', '.join(self.type(p, False, tv) for p in f.params)}], {self.type(f.ret, False, tv) if f.ret.name != 'void' else self.word('object')}]"
            return call if plain else f"_t.Union[{dotted(t.name)}, {call}]"
        self.used.add(t.name.rpartition("/")[0])
        i = self.ix.get(t.name)
        s = dotted(t.name) + (f"[{', '.join(self.type(a, False, tv) for a in t.args)}]" if t.args and i and len(i.tparams) == len(t.args) else "")
        if param and t.name in CONVERTS:
            extra = [s]
            for x in CONVERTS[t.name]:
                if x == "str":
                    k = IDS.get(t.args[0].name if t.name.endswith("/Holder") and t.args else t.name)
                    # Some engines merge "a known id, or any text" into "any text", and then have nothing to offer.
                    extra.append(f"_ids.{k}" if k else self.word("str"))
                else:
                    f = self.word("float")
                    extra.append(f"{self.word('tuple')}[{f}, {f}, {f}]" if x == "tuple" else self.type(cls(N.TYPES[x])))
            s = f"_t.Union[{', '.join(extra)}]"
        return s

    def var(self, name, taken=()) -> str:
        """Declares a type variable of the file."""
        n = name
        while n in taken:
            n += "_"
        self.vars.add(n)
        return n

    def method_vars(self, m, tv):
        return {**tv, **{x: self.var(x, tv.values()) for x, _ in m.tparams}}

    def family(self, name, children):
        yield name
        for c in children.get(name, ()):
            yield from self.family(c, children)

    def creatures(self) -> dict:
        """class -> the ids of its entities, so that spawn("wolf") is known to give a Wolf."""
        out = {}
        for f in self.ix.get(N.entity_types(self.ix)).fields.values():
            if f.static and f.type.name == N.MC + "world/entity/EntityType" and f.type.args and f.type.args[0].kind == "class":
                out.setdefault(f.type.args[0].name, []).append(f.name.lower())
        return out

    def functional(self, t):
        if t.name not in self.funcs:
            i = self.ix.get(t.name)
            self.funcs[t.name] = bool(i and i.flags & INTERFACE and self.ix.functional(T("class", t.name)))
        return self.ix.functional(t) if self.funcs[t.name] else None

    def params(self, m, tv, start=0):
        out, seen = [], set()
        for i, p in enumerate(m.params[start:], start):
            n = snake(m.names[i]) if i < len(m.names) else f"arg{i}"
            if p.name == N.TYPES["Gui"]:
                n = "gui"
            n = re.sub(r"\W", "_", n)
            n = n + "_" if keyword.iskeyword(n) or n in seen or n == "self" else n
            seen.add(n)
            if m.varargs and i == len(m.params) - 1 and p.kind == "array":
                out.append(f"*{n}: {self.type(p.args[0], True, tv)}")
            else:
                d = default(m, i)
                out.append(f"{n}: {self.type(p, True, tv)}" + (f" = {d}" if d is not None else ""))
        return out

    def klass(self, i: ClassInfo, children: dict, outer=(), top=True) -> "Node":
        if top:
            self.hidden = set()
            for c in self.family(i.name, children):
                k = self.ix.get(c)
                self.hidden |= WORDS & ({snake(x) for x in (*k.methods, *k.fields)} | {snake(x[3:]) for x in k.methods if x[:3] == "get"} | {h.name for h in self.helpers.get(c, ())})
        tv = {n: self.var(n, outer) for n, _ in i.tparams}
        bases = [self.type(s, False, tv) for s in ((i.super,) if i.super and i.super != OBJECT else ()) + tuple(i.ifaces) if s.name in self.known and s.name not in SIMPLE]
        if tv:
            bases.append(f"_t.Generic[{', '.join(tv.values())}]")
        node = Node(i.name, list(dict.fromkeys(bases)))
        jdk = i.name.startswith("java/")
        node.about = "" if jdk else self.notes.about(i.name)
        for c in children.get(i.name, ()):
            node.inner.append(self.klass(self.ix.get(c), children, (*outer, *tv.values()), False))
        attr = lambda n, ty, doc="": node.members.append(Member(n, None, ty, doc))
        taken, fields = {snake(k) for k in i.methods}, set()
        for f in i.fields.values():
            if f.flags & (PUBLIC | PROTECTED) and f.name.isidentifier() and "$" not in f.name and snake(f.name) not in taken:
                n = snake(f.name)
                fields.add(n)
                ty = self.type(f.type, False, tv)
                attr(n + "_" * keyword.iskeyword(n), f"_t.ClassVar[{ty}]" if f.static and not has_var(f.type) else ty, "" if jdk else self.notes.attribute(i.name, n, f.name).text)
        props, defs, mine = {}, {}, self.helpers.get(i.name, ())
        for name, ms in i.methods.items():
            n = "__init__" if name == "<init>" else snake(name)
            if "$" in name or not n.isidentifier():
                continue
            for m in ms:
                if m.flags & (PUBLIC | PROTECTED):
                    defs.setdefault(n + "_" * keyword.iskeyword(n), []).append((m, 0, None))
                    if not m.static and not m.params and m.ret.name != "void" and name[:3] == "get" and name[3:4].isupper():
                        props.setdefault(snake(name[3:]), (self.type(m.ret, False, tv), m))
        fixed = {h.name for h in mine if h.prop}
        for p, (ty, m) in props.items():
            if p not in taken and p not in fixed and p not in fields and p.isidentifier() and not keyword.iskeyword(p):
                attr(p, ty, "" if jdk else self.notes.method(i.name, m).text.replace("The result can be None", "Can be None"))
        for h in mine:
            if not h.prop:
                defs.setdefault(h.name, []).append((h.m, 1, h))
            elif h.m.name[0] == "g" or not any(x.prop == h.prop and x.m.name[0] == "g" for x in mine):
                attr(h.name, self.type(h.m.ret if h.m.name[0] == "g" else h.m.params[1], False, tv), h.doc)
        for x in list(self.ix.walk(T("class", i.name)))[1:]:       # a class that has its own set_block must not hide the easy one
            for h in self.helpers.get(x.name, ()):
                if not h.prop and h.name in defs:
                    defs[h.name].append((h.m, 1, h))
        for n, ms in defs.items():
            for m, skip, h in sorted(ms, key=lambda x: -x[1]):
                mt = self.method_vars(m, tv)
                static = m.static and not skip
                ps = self.params(m, mt, skip)
                note = self.notes.helper(h) if h else Note() if jdk else self.notes.method(i.name, m)
                told = {k: v for k, v in zip((p.partition(":")[0].lstrip("*") for p in ps), (note.params.get(snake(x)) for x in m.names[skip:])) if v}
                spawn = skip and n in ("spawn", "shoot")
                if spawn:
                    ps[0] = f"{ps[0].partition(':')[0]}: {self.type(m.params[1], False, mt)}"
                add = lambda q, ret: node.members.append(Member(n, tuple(q if static else ["self", *q]), ret, note.text, static, told))
                add(ps, "None" if n == "__init__" else self.type(m.ret, False, mt))
                if spawn:       # one more for each kind of creature that has a class of its own
                    first = ps[0].partition(":")[0]
                    for c, names in self.spawns.items():
                        if c in self.known:
                            self.used.add(c.rpartition("/")[0])
                            add([f"{first}: _t.Literal[" + ", ".join(f'"{x}"' for x in names) + "]", *ps[1:]], dotted(c))
                    add([f"{first}: {self.word('str')}", *ps[1:]], dotted(N.TYPES["Entity"]))
        if simple(i.name) in ("Vec3", "BlockPos"):
            for o in ("add", "sub", "mul"):
                node.members.append(Member(f"__{o}__", ("self", "other: _t.Any"), dotted(i.name)))
        if i.name == N.RT + "Task":
            node.members.append(Member("__await__", ("self",), "_t.Generator[_t.Any, _t.Any, T]"))
        return node


@dataclass
class Member:
    name: str
    params: tuple | None        # None: an attribute
    type: str
    doc: str = ""
    static: bool = False
    told: dict = field(default_factory=dict)        # what each parameter is

    @property
    def key(self):
        """The same for two versions when only the names of the parameters differ."""
        ps = self.params and tuple(re.sub(r"^(\*?)\w+:", r"\1", p) for p in self.params)
        return self.name, ps, self.static, self.type.replace("_b.", ""), *((p.replace("_b.", "") for p in ps) if ps else ())


    def short(self, types: bool) -> str:
        """The parameters, for people: gui, mouse_x, mouse_y"""
        plain = lambda x: re.sub(r"[\w.]+\.(\w+)", r"\1", x)
        out = []
        for p in self.params:
            n, _, t = p.partition(": ")
            if n != "self":
                t = re.split(r"[,\[\]]", plain(t.removeprefix("_t.Union[")))[0]
                out.append(f"{n}: {t}" if types and t else n)
        return ", ".join(out) + (f" -> {plain(self.type)[:60]}" if types and self.type != "None" else "")


@dataclass
class Node:
    """A class, before it is written."""
    full: str
    bases: list
    members: list = field(default_factory=list)
    inner: list = field(default_factory=list)
    doc: str = ""               # the versions it is in
    about: str = ""

    def lines(self, ind="") -> list[str]:
        out = [f"{ind}class {simple(self.full).rsplit('.', 1)[-1]}{'(' + ', '.join(self.bases) + ')' if self.bases else ''}:"]
        ind += "    "
        out += docstring(" ".join(filter(None, (self.doc, self.about))), {}, ind)
        for x in self.inner:
            out += x.lines(ind)
        many = Counter(m.name for m in self.members if m.params is not None)
        for m in self.members:
            if m.params is None:
                out.append(f"{ind}{m.name}: {m.type}")
                out += docstring(m.doc, {}, ind)
                continue
            if many[m.name] > 1:
                out.append(f"{ind}@_t.overload")
            if m.static:
                out.append(f"{ind}@staticmethod")
            out.append(f"{ind}def {m.name}({', '.join(m.params)}) -> {m.type}:" + ("" if m.doc or m.told else " ..."))
            out += docstring(m.doc, m.told, ind + "    ")
        if len(out) == 1:
            out.append(f"{ind}pass")
        return out


HEAD = "import typing as _t\nimport builtins as _b\nfrom pythonite import ids as _ids\n"


def has_var(t: T) -> bool:
    return t.kind == "var" or any(map(has_var, t.args))


def declare(names) -> str:
    return "".join(f'{v} = _t.TypeVar("{v}")\n' for v in sorted(names))


def ids(*every: Index) -> str:
    """The ids of the game, so that editors can complete them inside quotes."""
    names = {"ItemId": "item", "BlockId": "block", "EntityId": "entity", "EffectId": "effect", "AttributeId": "attribute", "ParticleId": "particle"}
    return "import typing as _t\n" + "".join(f"{k} = _t.Literal[\n    " + ",\n    ".join(f'"{x}"' for x in sorted(set().union(*(ix.ids[v] for ix in every)))) + "\n]\n" for k, v in names.items())


class Side:
    """Everything one Minecraft version has."""
    def __init__(self, label: str, ix: Index, jdk=True):
        self.label, self.ix, self.w = label, ix, Writer(ix)
        w, pkgs, children = self.w, {}, {}
        for n in sorted(w.known):
            i = ix.get(n)
            if not i.flags & (PUBLIC | PROTECTED) and "$" not in n:
                continue
            if "$" in n:
                if i.flags & (PUBLIC | PROTECTED):
                    children.setdefault(n.rpartition("$")[0], []).append(n)
            else:
                pkgs.setdefault(n.rpartition("/")[0], []).append(i)
        w.known = {i.name for v in pkgs.values() for i in v} | {c for v in children.values() for c in v}
        self.packages, self.nodes, self.names = {}, {}, {}
        for pkg, classes in pkgs.items():
            if jdk or not pkg.startswith("java/"):
                w.used, w.vars = set(), set()
                self.packages[pkg] = [w.klass(i, children) for i in classes], w.used, w.vars
        for ns, _, _ in self.packages.values():
            for n in ns:
                self.keep(n)
                self.names.setdefault(simple(n.full), []).append(n.full)

    def keep(self, n):
        self.nodes[n.full] = n
        for x in n.inner:
            self.keep(x)

    def above(self, full, name) -> list:
        """What a class gets from its parents under this name."""
        out = []
        for x in list(self.ix.walk(T("class", full)))[1:]:
            if x.name in self.nodes:
                out += [m for m in self.nodes[x.name].members if m.name == name]
        return out


def listed(labels) -> str:
    labels = list(labels)
    return labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " and " + labels[-1]


def merged(found: list, every: list) -> Node:
    """One class out of the same class in several versions, oldest first: found = [(Side, Node)]. What differs says so."""
    here, news = [s for s, _ in found], found[-1][1]
    gone = [s for s in every if s not in here]
    out = Node(news.full, news.bases, about=news.about)
    if gone:
        out.doc = f"Only in Minecraft {listed(s.label for s in here)}."
        moved = {}
        for s in gone:
            other = s.names.get(simple(news.full), [])
            if len(other) == 1 and "$" not in news.full:
                moved.setdefault(dotted(other[0]).rpartition(".")[0], []).append(s.label)
        out.doc += "".join(f" In {listed(v)} it is in {k}." for k, v in moved.items())
    inner = {}
    for s, n in found:
        for x in n.inner:
            inner.setdefault(x.full, []).append((s, x))
    out.inner = [merged(v, here) for v in inner.values()]
    if len({tuple(m.key for m in n.members) for _, n in found}) == 1:
        out.members = news.members
        return out
    names = dict.fromkeys(m.name for _, n in reversed(found) for m in n.members)
    by = {}
    for s, n in found:
        for m in n.members:
            by.setdefault(m.name, {}).setdefault(m.key, []).append((s, m))
    for name in names:
        kinds = by[name]
        has = {s: {k for k, v in kinds.items() if any(a is s for a, _ in v)} for s in here}
        for s in here:
            if not has[s] or len(has[s]) < len(kinds):
                has[s] |= {m.key for m in s.above(news.full, name)}         # inherited counts too
        some = [s for s in here if has[s]]
        attrs, forms = [], []
        for key, v in kinds.items():        # the forms that are not everywhere, oldest first
            on = [s.label for s in here if key in has[s]]
            if len(on) < len(some) and v[-1][1].params is not None:
                forms.append((listed(on), v[-1][1], on))
        everywhere = {s.label for s in some} == {x for _, _, l in forms for x in l}
        forms = [f[:2] for f in forms]
        plain = len({m.short(False) for _, m in forms}) == len(forms)
        differs = "" if len(forms) > 6 else "Differs: " + "; ".join(f"{on} ({m.short(not plain)})" for on, m in forms) + "." if everywhere else " ".join(f"({m.short(not plain)}) is only in {on}." for on, m in forms)
        for key, v in sorted(kinds.items(), key=lambda x: -here.index(x[1][-1][0])):
            m = replace(v[-1][1])
            on = [s for s in here if key in has[s]]
            if len(some) < len(here):
                note = f"Only in Minecraft {listed(s.label for s in some)}." + (f" {differs}" if len(on) < len(some) and differs else "")
            elif len(on) < len(here):
                note = differs or f"Minecraft {listed(s.label for s in on)}. Different in {listed(s.label for s in here if s not in on)}."
            else:
                note = ""
            m.doc = " ".join(filter(None, (note, m.doc)))
            if m.params is None:
                attrs.append(m)
            else:
                out.members.append(m)
        if len(attrs) > 1:          # one attribute can be written only once, so it gets both types
            strip = lambda t: re.sub(r"^_t\.ClassVar\[(.*)\]$", r"\1", t)
            u = f"_t.Union[{', '.join(strip(m.type) for m in attrs)}]"
            attrs = [Member(name, None, f"_t.ClassVar[{u}]" if attrs[0].type.startswith("_t.ClassVar") else u, " ".join(f"{listed(s.label for s in here if m.key in has[s])}: {strip(m.type).replace(chr(34), chr(39))}." for m in attrs))]
        if attrs and not any(k[1] is not None for k in kinds):
            out.members += attrs
    return out


def write(ix, out: Path):
    """All stubs, one file per package. For several versions: [("26.3", index), ("26.4", index)], oldest first."""
    many = ix if isinstance(ix, list) else [("", ix)]
    sides = [Side(label, x, jdk=x is many[-1][1]) for label, x in many]
    ix = many[-1][1]
    tmp = out.with_name(out.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    for pkg in dict.fromkeys(p for s in reversed(sides) for p in s.packages):
        have = [s for s in sides if pkg in s.packages]
        if len(sides) == 1 or pkg.startswith("java/"):
            nodes = have[-1].packages[pkg][0]
        else:
            found = {}
            for s in have:
                for n in s.packages[pkg][0]:
                    found.setdefault(n.full, []).append((s, n))
            nodes = [merged(found[k], sides) for k in sorted(found)]
        used, names = (set().union(*(s.packages[pkg][k] for s in have)) for k in (1, 2))
        d = tmp / pkg
        d.mkdir(parents=True, exist_ok=True)
        body = [l for n in nodes for l in n.lines()]
        (d / "__init__.pyi").write_text(HEAD + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(used)) + declare(names) + "\n" + "\n".join(body) + "\n", encoding="utf-8")
    for d in list(tmp.rglob("*")):
        if d.is_dir() and not (d / "__init__.pyi").exists():
            (d / "__init__.pyi").write_text("", encoding="utf-8")
    (tmp / "pythonite").mkdir()
    (tmp / "pythonite/__init__.pyi").write_text(api(ix, sides[-1].w), encoding="utf-8")
    (tmp / "pythonite/ids.pyi").write_text(ids(*(x for _, x in many)), encoding="utf-8")
    shutil.rmtree(out, ignore_errors=True)
    try:
        tmp.replace(out)
    except OSError:         # on Windows an open editor can hold on to the old folder
        shutil.copytree(tmp, out, dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)


def api(ix: Index, w: Writer) -> str:
    from .decls import SOUNDS
    from .helpers import docs
    from .hints import name_of
    lines = []
    for k, v in N.TYPES.items():
        if v.startswith(N.RT):
            continue
        p, _, c = v.rpartition("/")
        p = p.replace("/", ".")
        lines += [f"from {p} import {c} as {c}"] if c == k else [f"import {p}", f"{k}: _t.TypeAlias = {dotted(v)}"]
    w.used, w.vars, w.hidden = set(), {"T"}, set()
    body = []
    for k in ("Task", "Storage", "Menu", "Pen", "Column", "Place", "Advancement"):
        w.known.add(N.TYPES[k])
        body += [x.replace("pythonite.rt.", "") for x in w.klass(ix.get(N.TYPES[k]), {}).lines()]
    w.hidden = set()

    def shown(f):
        return ", ".join(f"{n}: {name_of(t)[0]}" for n, t in zip(f.names, f.params))
    ev = []
    for k, ms in ix.get(N.RT + "Events").methods.items():
        if ms[0].static and ms[0].flags & PUBLIC:
            d = docs().get(("Events", k), "")
            ev.append(f"    def {k}(self, f: _F) -> _F:\n        \"\"\"def f({shown(ix.functional(ms[0].params[0]))}){': ' + d if d else ''}\"\"\"")
    for k, (c, n) in N.FUNCTIONS.items():
        many = len(ix.get(c).methods[n]) > 1
        for m in ix.get(c).methods[n]:
            tv = w.method_vars(m, {})
            if many:
                body.append("@_t.overload")
            note = w.notes.function(k, m)
            body.append(f"def {k}({', '.join(w.params(m, tv))}) -> {w.type(m.ret, False, tv).replace('pythonite.rt.', '')}:")
            body += docstring(note.text, note.params, "    ")
    text = (Path(__file__).parent / "api.pyi").read_text(encoding="utf-8")
    text = text.replace("#EVENTS#", "\n".join(ev)).replace("#SOUNDS#", ", ".join(f'"{s}"' for s in SOUNDS))
    for c in ("EasyItem", "EasyBlock", "EasyLiquid", "EasyEnchantment"):
        for n, f in ix.get(N.RT + c).fields.items():
            text = text.replace(f"#{c}.{n}#", shown(ix.functional(f.type)) if n.startswith("on_") else "")
    head = HEAD + "\n".join(lines) + "\n" + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(w.used) if not u.startswith("pythonite"))
    return head + declare(w.vars) + told(text, w.notes.easy) + "\n".join(body) + "\n"


def told(text: str, notes: dict) -> str:
    """Puts what notes/easy.txt says about mod.item and the others in the file."""
    lines = text.split("\n")
    for c in reversed(ast.parse(text).body):
        for f in reversed(c.body if isinstance(c, ast.ClassDef) else ()):
            note = notes.get(f"pythonite.{c.name}", {}).get(("init" if f.name == "__init__" else f.name, None)) if isinstance(f, ast.FunctionDef) else None
            if note:
                names = [a.arg for a in (*f.args.args, *f.args.kwonlyargs)]
                doc = docstring(note.text or ast.get_docstring(f) or "", {n: note.params[n] for n in names if n in note.params}, "        ")
                start = f.body[0].lineno - 1
                if lines[start].endswith(": ...") and start == f.lineno - 1:
                    lines[start] = lines[start].removesuffix(" ...")
                    lines[start + 1:start + 1] = doc
                else:
                    lines[start:f.end_lineno] = doc
    return "\n".join(lines)
