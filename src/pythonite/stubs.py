"""Writes .pyi files, so editors can complete and explain Minecraft's classes with Python names."""
from __future__ import annotations

import keyword
import re
import shutil
from pathlib import Path

from . import names as N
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
        self.ix, self.used = ix, set()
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
        for f in self.ix.get(N.MC + "world/entity/EntityTypes").fields.values():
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

    def klass(self, i: ClassInfo, ind: str, out: list, children: dict, outer=()):
        if not ind:
            self.hidden = set()
            for c in self.family(i.name, children):
                k = self.ix.get(c)
                self.hidden |= WORDS & ({snake(x) for x in (*k.methods, *k.fields)} | {snake(x[3:]) for x in k.methods if x[:3] == "get"} | {h.name for h in self.helpers.get(c, ())})
        tv = {n: self.var(n, outer) for n, _ in i.tparams}
        bases = [self.type(s, False, tv) for s in ((i.super,) if i.super and i.super != OBJECT else ()) + tuple(i.ifaces) if s.name in self.known and s.name not in SIMPLE]
        if tv:
            bases.append(f"_t.Generic[{', '.join(tv.values())}]")
        out.append(f"{ind}class {simple(i.name).rsplit('.', 1)[-1]}{'(' + ', '.join(dict.fromkeys(bases)) + ')' if bases else ''}:")
        ind += "    "
        n0 = len(out)
        for c in children.get(i.name, ()):
            self.klass(self.ix.get(c), ind, out, children, (*outer, *tv.values()))
        taken = {snake(k) for k in i.methods}
        for f in i.fields.values():
            if f.flags & (PUBLIC | PROTECTED) and f.name.isidentifier() and "$" not in f.name and snake(f.name) not in taken:
                n = snake(f.name)
                ty = self.type(f.type, False, tv)
                out.append(f"{ind}{n + '_' if keyword.iskeyword(n) else n}: {f'_t.ClassVar[{ty}]' if f.static and not has_var(f.type) else ty}")
        props, defs, mine = {}, {}, self.helpers.get(i.name, ())
        for name, ms in i.methods.items():
            n = "__init__" if name == "<init>" else snake(name)
            if "$" in name or not n.isidentifier():
                continue
            for m in ms:
                if m.flags & (PUBLIC | PROTECTED):
                    defs.setdefault(n + "_" * keyword.iskeyword(n), []).append((m, 0, ""))
                    if not m.static and not m.params and m.ret.name != "void" and name[:3] == "get" and name[3:4].isupper():
                        props.setdefault(snake(name[3:]), self.type(m.ret, False, tv))
        fixed = {h.name for h in mine if h.prop}
        for p, ty in props.items():
            if p not in taken and p not in fixed and p.isidentifier() and not keyword.iskeyword(p):
                out.append(f"{ind}{p}: {ty}")
        for h in mine:
            if not h.prop:
                defs.setdefault(h.name, []).append((h.m, 1, h.doc))
            elif h.m.name[0] == "g" or not any(x.prop == h.prop and x.m.name[0] == "g" for x in mine):
                out.append(f"{ind}{h.name}: {self.type(h.m.ret if h.m.name[0] == 'g' else h.m.params[1], False, tv)}")
                if h.doc:
                    out.append(f'{ind}"""{h.doc}"""')
        for x in list(self.ix.walk(T("class", i.name)))[1:]:       # a class that has its own set_block must not hide the easy one
            for h in self.helpers.get(x.name, ()):
                if not h.prop and h.name in defs:
                    defs[h.name].append((h.m, 1, h.doc))
        for n, ms in defs.items():
            for m, skip, doc in sorted(ms, key=lambda x: -x[1]):
                mt = self.method_vars(m, tv)
                static = m.static and not skip
                spawn = skip and n in ("spawn", "shoot")
                if len(ms) > 1 or spawn:
                    out.append(f"{ind}@_t.overload")
                if static:
                    out.append(f"{ind}@staticmethod")
                ps = self.params(m, mt, skip)
                if spawn:
                    ps[0] = f"{ps[0].partition(':')[0]}: {self.type(m.params[1], False, mt)}"
                out.append(f"{ind}def {n}({', '.join(ps if static else ['self', *ps])}) -> {'None' if n == '__init__' else self.type(m.ret, False, mt)}:" + ("" if doc else " ..."))
                if doc:
                    out.append(f'{ind}    """{doc}"""')
                if spawn:       # one more for each kind of creature that has a class of its own
                    first = ps[0].partition(":")[0]
                    rest, text = ", ".join(["self", "{}", *ps[1:]]), self.word("str")
                    for c, names in self.spawns.items():
                        if c in self.known:
                            self.used.add(c.rpartition("/")[0])
                            lit = ", ".join(f'"{x}"' for x in names)
                            out += [f"{ind}@_t.overload", f"{ind}def {n}({rest.format(f'{first}: _t.Literal[{lit}]')}) -> {dotted(c)}: ..."]
                    e = dotted(N.TYPES["Entity"])
                    out += [f"{ind}@_t.overload", f"{ind}def {n}({rest.format(f'{first}: {text}')}) -> {e}: ..."]
        me = simple(i.name)
        if me in ("Vec3", "BlockPos"):
            for o in ("add", "sub", "mul"):
                out.append(f"{ind}def __{o}__(self, other: _t.Any) -> {dotted(i.name)}: ...")
        if i.name == N.RT + "Task":
            out.append(f"{ind}def __await__(self) -> _t.Generator[_t.Any, _t.Any, T]: ...")
        if len(out) == n0:
            out.append(f"{ind}pass")


HEAD = "import typing as _t\nimport builtins as _b\nfrom pythonite import ids as _ids\n"


def has_var(t: T) -> bool:
    return t.kind == "var" or any(map(has_var, t.args))


def declare(names) -> str:
    return "".join(f'{v} = _t.TypeVar("{v}")\n' for v in sorted(names))


def ids(ix: Index) -> str:
    """The ids of the game, so that editors can complete them inside quotes."""
    names = {"ItemId": ix.ids["item"], "BlockId": ix.ids["block"], "EntityId": ix.ids["entity"], "EffectId": ix.ids["effect"], "AttributeId": ix.ids["attribute"], "ParticleId": ix.ids["particle"]}
    return "import typing as _t\n" + "".join(f"{k} = _t.Literal[\n    " + ",\n    ".join(f'"{x}"' for x in sorted(v)) + "\n]\n" for k, v in names.items())


def write(ix: Index, out: Path):
    """All stubs, one file per package."""
    w = Writer(ix)
    tmp = out.with_name(out.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    pkgs, children = {}, {}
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
    for pkg, classes in pkgs.items():
        w.used, w.vars, body = set(), set(), []
        for i in classes:
            w.klass(i, "", body, children)
        d = tmp / pkg
        d.mkdir(parents=True, exist_ok=True)
        (d / "__init__.pyi").write_text(HEAD + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(w.used)) + declare(w.vars) + "\n" + "\n".join(body) + "\n", encoding="utf-8")
    for d in list(tmp.rglob("*")):
        if d.is_dir() and not (d / "__init__.pyi").exists():
            (d / "__init__.pyi").write_text("", encoding="utf-8")
    (tmp / "pythonite").mkdir()
    (tmp / "pythonite/__init__.pyi").write_text(api(ix, w), encoding="utf-8")
    (tmp / "pythonite/ids.pyi").write_text(ids(ix), encoding="utf-8")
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
    for k in ("Task", "Storage"):
        w.known.add(N.TYPES[k])
        body2 = []
        w.klass(ix.get(N.TYPES[k]), "", body2, {})
        body += [x.replace("pythonite.rt.", "") for x in body2]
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
            body.append(f"def {k}({', '.join(w.params(m, tv))}) -> {w.type(m.ret, False, tv).replace('pythonite.rt.', '')}: ...")
    text = (Path(__file__).parent / "api.pyi").read_text(encoding="utf-8")
    text = text.replace("#EVENTS#", "\n".join(ev)).replace("#SOUNDS#", ", ".join(f'"{s}"' for s in SOUNDS))
    for c in ("EasyItem", "EasyBlock"):
        for n, f in ix.get(N.RT + c).fields.items():
            text = text.replace(f"#{c}.{n}#", shown(ix.functional(f.type)) if n.startswith("on_") else "")
    head = HEAD + "\n".join(lines) + "\n" + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(w.used) if not u.startswith("pythonite"))
    return head + declare(w.vars) + text + "\n".join(body) + "\n"
