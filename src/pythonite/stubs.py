"""Writes .pyi files, so editors can complete and explain Minecraft's classes with Python names."""
from __future__ import annotations

import keyword
import shutil
from pathlib import Path

from . import names as N
from .helpers import CONVERTS, default, fits, helpers, snake
from .index import INTERFACE, LIST, MAP, OBJECT, PROTECTED, PUBLIC, SET, STRING, T, ClassInfo, Index, cls, simple

ROOTS = ("net/minecraft/", "net/fabricmc/fabric/api/", "net/fabricmc/loader/api/", "com/mojang/", "org/joml/", "org/slf4j/", "java/util/", "java/lang/", "java/io/", "java/nio/", "java/time/")
SKIP = ("java/lang/foreign", "java/lang/classfile", "java/lang/constant", "java/lang/invoke", "java/lang/module", "java/lang/runtime")
PRIMS = {"boolean": "bool", "double": "float", "float": "float", "void": "None", "char": "str"}
SIMPLE = {STRING.name: "str", "java/lang/CharSequence": "str", LIST: "list", MAP: "dict", SET: "set", "java/util/ArrayList": "list", "java/lang/Integer": "int", "java/lang/Long": "int",
          "java/lang/Double": "float", "java/lang/Float": "float", "java/lang/Boolean": "bool", "java/lang/Object": "object", "java/lang/Void": "None", "java/lang/Class": "type",
          "java/lang/Runnable": "Callable[[], object]", "java/lang/Number": "float"}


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

    def type(self, t: T, param=False, tv=frozenset()) -> str:
        if t.kind == "prim":
            return PRIMS.get(t.name, "int")
        if t.kind == "array":
            return f"list[{self.type(t.args[0], False, tv)}]"
        if t.kind == "var":
            return t.name if t.name in tv else "Any"
        if t.kind != "class":
            return "Any"
        if t.name in SIMPLE:
            s, n = SIMPLE[t.name], {LIST: 1, "java/util/ArrayList": 1, MAP: 2, SET: 1, "java/lang/Class": 1}.get(t.name, 0)
            return f"{s}[{', '.join(self.type(a, False, tv) for a in t.args)}]" if n and len(t.args) == n else s
        if t.name not in self.known and not t.name.startswith(N.RT + "Fn$"):
            return "Any"
        if param and (t.name.startswith(("java/util/function/", N.RT)) or t.name not in CONVERTS and t.name != N.MC + "core/Holder") and (f := self.functional(t)):
            return ("" if t.name.startswith(("java/util/function/", N.RT)) else dotted(t.name) + " | ") + f"Callable[[{', '.join(self.type(p, False, tv) for p in f.params)}], {self.type(f.ret, False, tv) if f.ret.name != 'void' else 'object'}]"
        self.used.add(t.name.rpartition("/")[0])
        i = self.ix.get(t.name)
        s = dotted(t.name) + (f"[{', '.join(self.type(a, False, tv) for a in t.args)}]" if t.args and i and len(i.tparams) == len(t.args) else "")
        if param and t.name in CONVERTS:
            extra = []
            for x in CONVERTS[t.name]:
                extra.append("tuple[float, float, float]" if x == "tuple" else x if x == "str" else self.type(cls(N.TYPES[x])))
            s = " | ".join([s, *extra])
        return s

    def functional(self, t):
        if t.name not in self.funcs:
            i = self.ix.get(t.name)
            self.funcs[t.name] = bool(i and i.flags & INTERFACE and self.ix.functional(T("class", t.name)))
        return self.ix.functional(t) if self.funcs[t.name] else None

    def params(self, m, tv, start=0):
        out, seen = [], set()
        for i, p in enumerate(m.params[start:], start):
            n = snake(m.names[i]) if i < len(m.names) else f"arg{i}"
            n = n + "_" if keyword.iskeyword(n) or n in seen or n == "self" else n
            seen.add(n)
            if m.varargs and i == len(m.params) - 1 and p.kind == "array":
                out.append(f"*{n}: {self.type(p.args[0], True, tv)}")
            else:
                d = default(m, i)
                out.append(f"{n}: {self.type(p, True, tv)}" + (f" = {d}" if d is not None else ""))
        return out

    def klass(self, i: ClassInfo, ind: str, out: list, children: dict, outer=frozenset()):
        tv = frozenset(n for n, _ in i.tparams)
        gen = f"[{', '.join(n for n, _ in i.tparams)}]" if i.tparams else ""
        bases = [self.type(s, False, tv) for s in ((i.super,) if i.super and i.super != OBJECT else ()) + tuple(i.ifaces) if s.name in self.known and s.name not in SIMPLE]
        out.append(f"{ind}class {simple(i.name).rsplit('.', 1)[-1]}{gen}{'(' + ', '.join(dict.fromkeys(bases)) + ')' if bases else ''}:")
        ind += "    "
        n0 = len(out)
        for c in children.get(i.name, ()):
            self.klass(self.ix.get(c), ind, out, children, tv)
        taken = {snake(k) for k in i.methods}
        for f in i.fields.values():
            if f.flags & (PUBLIC | PROTECTED) and f.name.isidentifier() and "$" not in f.name and snake(f.name) not in taken:
                n = snake(f.name)
                ty = self.type(f.type, False, tv)
                out.append(f"{ind}{n + '_' if keyword.iskeyword(n) else n}: {f'ClassVar[{ty}]' if f.static and not any(v in ty for v in tv) else ty}")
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
        for n, ms in defs.items():
            for m, skip, doc in sorted(ms, key=lambda x: -x[1]):
                mt = tv | {x for x, _ in m.tparams}
                static = m.static and not skip
                if len(ms) > 1:
                    out.append(f"{ind}@overload")
                if static:
                    out.append(f"{ind}@staticmethod")
                g = f"[{', '.join(x for x, _ in m.tparams)}]" if m.tparams else ""
                ps = self.params(m, mt, skip)
                out.append(f"{ind}def {n}{g}({', '.join(ps if static else ['self', *ps])}) -> {'None' if n == '__init__' else self.type(m.ret, False, mt)}:" + ("" if doc else " ..."))
                if doc:
                    out.append(f'{ind}    """{doc}"""')
        me = simple(i.name)
        if me in ("Vec3", "BlockPos"):
            for o in ("add", "sub", "mul"):
                out.append(f"{ind}def __{o}__(self, other: Any) -> {dotted(i.name)}: ...")
        if i.name == N.RT + "Task":
            out.append(f"{ind}def __await__(self) -> Generator[Any, Any, T]: ...")
        if len(out) == n0:
            out.append(f"{ind}pass")


HEAD = "from typing import Any, Callable, ClassVar, overload\n"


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
        w.used, body = set(), []
        for i in classes:
            w.klass(i, "", body, children)
        d = tmp / pkg
        d.mkdir(parents=True, exist_ok=True)
        (d / "__init__.pyi").write_text(HEAD + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(w.used)) + "\n" + "\n".join(body) + "\n", encoding="utf-8")
    for d in list(tmp.rglob("*")):
        if d.is_dir() and not (d / "__init__.pyi").exists():
            (d / "__init__.pyi").write_text("", encoding="utf-8")
    (tmp / "pythonite").mkdir()
    (tmp / "pythonite/__init__.pyi").write_text(api(ix, w), encoding="utf-8")
    shutil.rmtree(out, ignore_errors=True)
    try:
        tmp.replace(out)
    except OSError:         # on Windows an open editor can hold on to the old folder
        shutil.copytree(tmp, out, dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)


def api(ix: Index, w: Writer) -> str:
    from .decls import SOUNDS
    from .helpers import docs
    lines = ["from typing import Any, Callable, ClassVar, Concatenate, Generator, Literal, Self, TypeVar, overload", '_F = TypeVar("_F")', "type _Deco = Callable[[Any], Any]"]
    for k, v in N.TYPES.items():
        if v.startswith(N.RT):
            continue
        p, _, c = v.rpartition("/")
        lines += [f"import {p.replace('/', '.')}", f"{k} = {dotted(v)}"]
    lines += ["from net.minecraft.world.item import ToolMaterial", "from net.minecraft.tags import TagKey", ""]
    w.used = set()
    body = []
    for k in ("Task", "Storage"):
        w.known.add(N.TYPES[k])
        body2 = []
        w.klass(ix.get(N.TYPES[k]), "", body2, {})
        body += [x.replace("pythonite.rt.", "") for x in body2]
    ev = []
    for k, ms in ix.get(N.RT + "Events").methods.items():
        if ms[0].static and ms[0].flags & PUBLIC:
            f = ix.functional(ms[0].params[0])
            d = docs().get(("Events", k), "")
            ev.append(f"    def {k}(self, f: _F) -> _F:\n        \"\"\"def f({', '.join(f.names)}){': ' + d if d else ''}\"\"\"")
    for k, (c, n) in N.FUNCTIONS.items():
        for m in ix.get(c).methods[n]:
            g = f"[{', '.join(x for x, _ in m.tparams)}]" if m.tparams else ""
            tv = frozenset(x for x, _ in m.tparams)
            if len(ix.get(c).methods[n]) > 1:
                body.append("@overload")
            body.append(f"def {k}{g}({', '.join(w.params(m, tv))}) -> {w.type(m.ret, False, tv).replace('pythonite.rt.', '')}: ...")
    text = (Path(__file__).parent / "api.pyi").read_text(encoding="utf-8")
    text = text.replace("#EVENTS#", "\n".join(ev)).replace("#SOUNDS#", ", ".join(f'"{s}"' for s in SOUNDS))
    return "\n".join(lines) + "\n" + "".join(f"import {u.replace('/', '.')}\n" for u in sorted(w.used) if not u.startswith("pythonite")) + text + "\n".join(body) + "\n"
