"""Puts the compiled pieces together: Java files, metadata and resources."""
from __future__ import annotations

import ast
import json
import re
import textwrap
from pathlib import Path

from . import names as N
from .assets import Assets
from .decls import Decls, Step
from .errors import CompileError, CompileErrors, suggest
from .exprs import Ctx, PY, guard
from .index import ABSTRACT, OBJECT, STRING, VOID, Index, T, _P, box, erase, java, simple
from .project import MINECRAFT
from .program import E, Func, Module, Program, UClass, ident, own_nodes, q, zero, empty
from . import stmts  # noqa: F401  (registers Body)

HERE = Path(__file__).parent


class JavaFile:
    """Java source that remembers which Python line each of its lines came from."""

    def __init__(self, name: str, package: str, py: str):
        self.name, self.package, self.py = name, package, py
        self.lines: list[str] = []
        self.map: list[tuple[int, int]] = []

    def add(self, text, line=None, indent=0):
        parts = text.split("\n")
        for k, part in enumerate(parts):
            m = re.match(r"\x01(\d*)\x02", part)
            if m:
                part = part[m.end():]
                line = int(m[1]) if m[1] else None
            if line:
                self.map.append((len(self.lines) + 1, line))
            self.lines.append("    " * indent + part)

    def body(self, lines, indent):
        for i, t, ln in lines:
            self.add(t, ln, indent + i)


class Compiler:
    def __init__(self, index: Index, modid: str, modname: str, root: Path, testing=False, minecraft=MINECRAFT, patches=False):
        self.prog = Program(index, modid, minecraft, patches)
        self.assets = Assets(modid, root)
        self.assets.modname = modname
        self.d = Decls(self.prog, self.assets, testing)
        self.modid, self.modname, self.root, self.testing = modid, modname, root, testing
        self.base = f"pythonite.mods.{modid.replace('-', '_')}"
        self.clients: set = set()

    # ------------------------------------------------------------------ reading

    def compile(self, files: dict[str, Path]):
        errors = []
        for name, path in files.items():
            try:
                self.prog.modules[name] = Module(self.prog, name, path, path.read_text(encoding="utf-8-sig"))
            except CompileErrors as e:
                errors += e.errors
        if errors:
            raise CompileErrors(errors)
        mods = self.prog.modules
        self.d.load(mods)
        for m in mods.values():
            for f in [*m.funcs.values()]:
                if f.code is None and not f.python:
                    self.d.guarded(m, f.node, lambda: self.prog.compile_func(f))
        self.check_python()
        if not any(m.is_mod for m in mods.values()):
            m = next(iter(mods.values()))
            self.prog.report(CompileError("this mod never creates `mod`", None, "add `mod = Mod()` near the top of main.py"), m)
        if not self.prog.errors:
            self.split_sides()
        if self.prog.errors:
            raise CompileErrors(sorted(self.prog.errors, key=lambda e: (str(e.path), e.line or 0)))

    def check_python(self):
        """@python functions run elsewhere, so they can't see the rest of the mod."""
        import builtins
        for f in self.d.python:
            mine = {x.name for x in self.d.python}
            local = {a.arg for a in f.node.args.args}
            for n in ast.walk(f.node):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    local.add(n.id)
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    local |= {(a.asname or a.name).split(".")[0] for a in n.names}
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler)) and n.name:
                    local.add(n.name)
                elif isinstance(n, ast.arg):
                    local.add(n.arg)
            ann = {id(x) for a in [*(y.annotation for y in f.node.args.args), f.node.returns] if a is not None for x in ast.walk(a)}
            for s in f.node.body:
                for n in ast.walk(s):
                    if isinstance(n, ast.Name) and id(n) not in ann and n.id not in local and n.id not in mine and not hasattr(builtins, n.id):
                        known = n.id in f.module.names or n.id in f.module.globals or n.id in f.module.funcs or n.id in f.module.classes
                        self.prog.report(CompileError(f"`{n.id}` can't be used in a @python function", n, "it runs in a separate Python program; pass the value in as an argument" if known else f"import it inside the function: import {n.id}"), f.module)

    # ------------------------------------------------------------------ client and server

    def split_sides(self):
        """Code that touches the screen must not be loaded by a dedicated server."""
        funcs = {f.key: f for m in self.prog.modules.values() for f in [*m.funcs.values(), *(g.func for g in m.globals.values() if hasattr(g, "func"))]}
        self.funcs = funcs
        uses = {k: list(f.uses) for k, f in funcs.items()}
        clients = {k for k, f in funcs.items() if getattr(f, "force_client", False)}
        for st in self.d.steps:
            text = "".join(t for _, t, _ in st.lines)
            for mod, name in re.findall(r"\x03([^:]*):([^\x04]*)\x04 = ", text):
                uses.setdefault((mod, name), []).extend(st.uses if st.common is None else [])
                if st.client:
                    clients.add((mod, name))
        for m in self.prog.modules.values():
            for g in m.globals.values():
                if g.type is not None and g.type.kind == "class" and g.type.name.startswith(N.CLIENT):
                    clients.add((m.name, g.jname))
        hit = lambda us: next(((k, n) for k, n in us if k[0] == "client" and k not in funcs or k in clients), None)
        changed = True
        while changed:
            changed = False
            for k, us in uses.items():
                if k not in clients and hit(us):
                    clients.add(k)
                    changed = True
        self.clients = clients
        for st in self.d.steps:
            h = hit(st.uses)
            if h and st.common:
                self.side_error(st, h, uses, hit)
            elif h:
                st.client = True
        for mod, lst in ((m, m.funcs.values()) for m in self.prog.modules.values()):
            for f in lst:
                if f.remote == "server_call" and f.key in clients:
                    h = hit(f.uses)
                    self.prog.report(CompileError(f"`{f.name}` runs on the server, but it uses {self.what(h[0])}", h[1], "only the player's own game has a screen; use a @mod.client_call function for that part"), f.module)

    def what(self, k):
        return f"{simple(k[1])}, which only exists in the player's own game" if k[0] == "client" and "/" in k[1] else k[1] if k[0] == "client" else f"`{k[1]}`, which uses client-only code"

    def side_error(self, st: Step, h, uses, hit):
        k, node = h
        m = st.module
        while k in uses and k[0] != "client":
            nxt = hit(uses[k])
            m = self.prog.modules.get(k[0], m)
            if not nxt or nxt[0] == k:
                break
            k, node = nxt
        self.prog.report(CompileError(f"{st.common} runs on the server, but this uses {self.what(k)}", node, "to change something on the player's screen, call a @mod.client_call function from here"), m)

    # ------------------------------------------------------------------ names

    QUALIFIED = re.compile(r"\b(?:net|com|org|java|pythonite)(?:\.[a-z_][a-z_0-9]*)+\.([A-Z]\w*)")

    def tidy(self, jf: JavaFile) -> str:
        """The finished text of a file, with imports instead of long names."""
        text = self.resolve("\n".join(jf.lines))
        taken = {c for m in self.prog.modules.values() for c in m.classes} | {"Common", "Client", "ModMain", "ModClient", jf.name}
        taken |= set(re.findall(r"\b(String|Object|Integer|Double|Long|Boolean|Float|Character|Class|Math|Enum|Record|Override|Iterable|Comparable|Runnable|Thread|Throwable|Void)\b", "String Object Integer Double Long Boolean Float Character Class Math Enum Record Override Iterable Comparable Runnable Thread Throwable Void"))
        code = re.split(r'("(?:\\.|[^"\\])*")', text)
        found: dict[str, set] = {}
        for c in code[::2]:
            for m in self.QUALIFIED.finditer(c):
                found.setdefault(m[1], set()).add(m[0])
        used = {w for c in code[::2] for w in re.findall(r"(?<![\w.])[A-Z]\w*", c)}
        short = {next(iter(f)): n for n, f in found.items() if len(f) == 1 and n not in taken and n not in used and not next(iter(f)).startswith("java.lang.")}
        for i in range(0, len(code), 2):
            code[i] = self.QUALIFIED.sub(lambda m: short.get(m[0], m[0]), code[i])
        imports = sorted(f"import {f};" for f in short if f.rpartition(".")[0] != jf.package)
        lines = "".join(code).split("\n")
        if imports and jf.package:
            at = next(i for i, l in enumerate(lines) if l.startswith("package ")) + 1
            new = ["", *imports]
            lines[at:at] = new
            jf.map = [(a + len(new) if a > at else a, b) for a, b in jf.map]
        return "\n".join(lines) + "\n"

    def resolve(self, s: str) -> str:
        def one(m):
            mod = self.prog.modules[m[1]]
            return f"{mod.pkg.replace('/', '.')}.{'Client' if (m[1], m[2]) in self.clients else 'Common'}.{m[2]}"
        s = re.sub(r"\x03([^:]*):([^\x04]*)\x04", one, s)
        return s.replace("pythonite.rt.", f"{self.base}.rt.")

    # ------------------------------------------------------------------ Java files

    def java_files(self) -> dict[str, JavaFile]:
        out = {}
        for m in self.prog.modules.values():
            pkg, py = m.pkg.replace("/", "."), m.name.replace(".", "/") + ".py"
            for client in (False, True):
                jf = self.module_class(m, pkg, py, client)
                if jf:
                    out[f"{m.pkg}/{jf.name}"] = jf
            for c in m.classes.values():
                out[f"{m.pkg}/{c.name}"] = self.user_class(c, pkg, py)
        for path, text in self.d.java_files.items():
            jf = out[path] = JavaFile(path.rsplit("/", 1)[1], path.rsplit("/", 1)[0].replace("/", "."), "main.py")
            jf.add(text.rstrip("\n"))
        self.entrypoints(out)
        self.mixins(out)
        return out

    def start(self, name, pkg, py):
        jf = JavaFile(name, pkg, py)
        jf.add(f"// Made by Pythonite from {py}. Changes here are lost on the next build.")
        jf.add(f"package {pkg};")
        jf.add("")
        return jf

    def module_class(self, m: Module, pkg, py, client):
        side = lambda k: (k in self.clients) == client
        fields = [(g.jname, g.type) for g in m.globals.values() if g.type is not None and side((m.name, g.jname))]
        fields += [(n, t) for (mod, n), t in self.d.fields.items() if mod == m.name and side((mod, n))]
        funcs = [f for k, f in self.funcs.items() if k[0] == m.name and f.code is not None and side(k)]
        steps = [s for s in self.d.steps if s.module is m and s.client == client and s.lines]
        if client and not (fields or funcs or steps):
            return None
        jf = self.start("Client" if client else "Common", pkg, py)
        jf.add(f"public final class {jf.name} {{")
        for n, t in fields:
            jf.add(f"public static {java(t)} {n};", None, 1)
        jf.add("private static boolean ready_;", None, 1)
        jf.add("")
        jf.add("public static void init() {", None, 1)
        jf.add("if (ready_) return;", None, 2)
        jf.add("ready_ = true;", None, 2)
        for d in self.deps(m):
            if not client or self.module_class_exists(d):
                jf.add(f"{d.pkg.replace('/', '.')}.{jf.name}.init();", None, 2)
        for s in steps:
            jf.add("{", None, 2)
            jf.body(s.lines, 3)
            jf.add("}", None, 2)
        jf.add("}", None, 1)
        for f in funcs:
            jf.add("")
            ps = ", ".join(f"{java(t)} {ident(n)}" for n, t, _ in f.params)
            jf.add(f"public static {java(f.ret or VOID)} {f.jname}({ps}) {{", f.node.lineno, 1)
            jf.body(f.code, 2)
            jf.add("}", None, 1)
        jf.add("}")
        return jf

    def module_class_exists(self, m):
        return any(k[0] == m.name for k in self.clients) or any(s.module is m and s.client and s.lines for s in self.d.steps)

    def deps(self, m: Module):
        out = []
        for e in m.names.values():
            d = e.data[0] if e.kind == "from" else self.prog.modules.get(e.data) if e.kind == "pkg" else None
            if d and d is not m and d not in out:
                out.append(d)
        return out

    def param(self, ov, i, t: T):
        """The exact parameter type Java wants when a method is overridden."""
        if t.kind in ("unknown", "var") and ov is not None and ov.desc:
            p = _P(ov.desc)
            p.i = 1
            for _ in range(i):
                p.type()
            return p.type()
        return erase(t)

    def user_class(self, c: UClass, pkg, py):
        jf, info, me = self.start(c.name, pkg, py), c.info, c.name
        line = c.node.lineno
        ifs = ", ".join(java(i) for i in info.ifaces)
        if c.enum is not None:
            ctx = Ctx(self.prog, c.module)
            vt = info.fields["value"].type if c.enum else OBJECT
            jf.add(f"public enum {me}{' implements ' + ifs if ifs else ''} {{", line)
            jf.add(", ".join(f"{n}({ctx.coerce(ctx.value(v), vt, v)})" for n, v in c.enum) + ";", line, 1)
            jf.add(f"public final {java(vt)} value;", None, 1)
            jf.add(f"{me}({java(vt)} value) {{ this.value = value; }}", None, 1)
        else:
            jf.add(f"public class {me}{'' if info.super == OBJECT else ' extends ' + java(info.super)}{' implements ' + ifs if ifs else ''} {{", line)
        for n, (t, v, static, saved) in c.fields.items():
            code = empty(t) if v is None and saved and n not in c.nullable else None
            if v is not None and not (c.dataclass and not static):
                ctx = Ctx(self.prog, c.module)
                code = ctx.coerce(ctx.expr(v, t), t, v, f"`{n}`")
                if ctx.pro or ctx.throws:
                    code = f"{PY}.<{java(t, True)}>run(() -> {{ try {{ {' '.join(ctx.pro)} return {code}; }} catch (Throwable e_) {{ throw {PY}.sneaky(e_); }} }})"
            jf.add(f"public {'static ' if static else ''}{java(t)} {ident(n)}{' = ' + code if code else ''};", getattr(v, "lineno", None), 1)
        for x in c.extra:
            jf.add(x, line, 1)
        if c.enum is None:
            self.constructors(jf, c, line)
        for f in c.funcs.values():
            self.method(jf, f)
        jf.add("}")
        return jf

    def constructors(self, jf, c: UClass, line):
        me, fs = c.name, [(n, v[0]) for n, v in c.fields.items() if not v[2]]
        if c.init:
            ps = ", ".join(f"{java(t)} {ident(n)}" for n, t, _ in c.init.params)
            jf.add(f"public {me}({ps}) {{", c.init.node.lineno, 1)
            jf.body(c.init.code or [], 2)
            jf.add("}", None, 1)
        elif c.dataclass:
            jf.add(f"public {me}({', '.join(f'{java(t)} {ident(n)}' for n, t in fs)}) {{ {' '.join(f'this.{ident(n)} = {ident(n)};' for n, _ in fs)} }}", line, 1)
        elif c.ctor:
            jf.add(c.ctor, line, 1)
        else:
            seen = set()
            for m in c.info.methods.get("<init>", []):
                ps = [java(erase(t, dict(m.tparams))) for t in m.params]
                if tuple(ps) not in seen:
                    seen.add(tuple(ps))
                    jf.add(f"public {me}({', '.join(f'{t} p{i}' for i, t in enumerate(ps))}) {{ super({', '.join(f'p{i}' for i in range(len(ps)))}); }}", line, 1)
        if c.dataclass and "__eq__" not in c.funcs:
            eq = " && ".join(f"{PY}.eq({ident(n)}, o_.{ident(n)})" for n, _ in fs) or "true"
            jf.add(f"@Override public boolean equals(Object other) {{ return other instanceof {me} o_ && {eq}; }}", line, 1)
            jf.add(f"@Override public int hashCode() {{ return java.util.Objects.hash({', '.join(ident(n) for n, _ in fs)}); }}", line, 1)
        if c.dataclass and "__str__" not in c.funcs:
            parts = ' + ", " + '.join(f'"{n}=" + {PY}.repr({ident(n)})' for n, _ in fs) or '""'
            jf.add(f'@Override public String toString() {{ return "{me}(" + {parts} + ")"; }}', line, 1)

    def method(self, jf, f: Func):
        ov, node = f.override, f.node
        ps, head = [], []
        for i, (n, t, _) in enumerate(f.params):
            j, raw = ident(n), self.param(ov, i, t) if ov is not None else t
            if ov is not None and (t.args or raw.name != t.name):
                ps.append(f"{java(raw)} {j}_raw")
                head.append((0, f"{java(t)} {j} = ({java(t)}) (Object) {j}_raw;", node.lineno))
            else:
                ps.append(f"{java(raw)} {j}")
        code, name = head + (f.code or []), f.jname
        jf.add("")
        if ov is not None and f.is_async:
            jf.add(f"@Override public void {name}({', '.join(ps)}) {{ {name}_async({', '.join(p.split()[-1] for p in ps)}); }}", node.lineno, 1)
            jf.add(f"private {java(f.ret)} {name}_async({', '.join(ps)}) {{", node.lineno, 1)
        else:
            r = f.ret or VOID
            if ov is not None:
                r = erase(r) if r.kind == "class" else self.ret_from_desc(ov) if r.kind in ("unknown", "var") else r
            jf.add(f"{'@Override ' if ov is not None else ''}public {'static ' if f.static else ''}{java(r)} {name}({', '.join(ps)}) {{", node.lineno, 1)
        jf.body(code, 2)
        jf.add("}", None, 1)

    @staticmethod
    def ret_from_desc(m):
        p = _P(m.desc)
        p.i = m.desc.index(")") + 1
        return p.type()

    def entrypoints(self, out):
        mods = list(self.prog.modules.values())
        path = self.base.replace(".", "/")
        jf = self.start("ModMain", self.base, "main.py")
        jf.add("public final class ModMain implements net.fabricmc.api.ModInitializer {")
        jf.add("@Override public void onInitialize() {", None, 1)
        jf.add(f"pythonite.rt.Mods.MOD = {q(self.modid)};", None, 2)
        jf.add(f"{PY}.LOG = org.slf4j.LoggerFactory.getLogger({q(self.modname)});", None, 2)
        jf.add("pythonite.rt.Clock.init();", None, 2)
        for m in mods:
            jf.add(f"{m.pkg.replace('/', '.')}.Common.init();", None, 2)
        if self.d.tabs:
            C = "net.minecraft.network.chat.Component"
            jf.add(f"var tabs = new java.util.LinkedHashMap<String, java.util.Map.Entry<{C}, java.util.function.Supplier<net.minecraft.world.item.ItemStack>>>();", None, 2)
            for t, v in self.d.tabs.items():
                self.assets.lang.setdefault(f"itemGroup.{self.modid}.{t}", self.modname if t == "main" else self.d.title(t))
                icon = v[0] if v else "net.minecraft.world.item.ItemStack.EMPTY"
                jf.add(f"tabs.put({q(t)}, java.util.Map.entry({C}.translatable({q(f'itemGroup.{self.modid}.{t}')}), () -> {icon}));", None, 2)
            jf.add("pythonite.rt.Mods.tabs(tabs);", None, 2)
        elif any("Mods.item(" in t or "Mods.block(" in t for s in self.d.steps for _, t, _ in s.lines):
            jf.add("pythonite.rt.Mods.tabs(java.util.Map.of());", None, 2)
        jf.add("}", None, 1)
        jf.add("}")
        out[f"{path}/ModMain"] = jf
        self.has_client = any(self.module_class_exists(m) for m in mods)
        if self.has_client:
            jf = self.start("ModClient", self.base, "main.py")
            jf.add("public final class ModClient implements net.fabricmc.api.ClientModInitializer {")
            jf.add("@Override public void onInitializeClient() {", None, 1)
            jf.add("pythonite.rt.EasyClient.init();", None, 2)
            for m in mods:
                if self.module_class_exists(m):
                    jf.add(f"{m.pkg.replace('/', '.')}.Client.init();", None, 2)
            jf.add("}", None, 1)
            jf.add("}")
            out[f"{path}/ModClient"] = jf
        if self.d.tests:
            for m in mods:
                ts = [t for t in self.d.tests if t[4] is m]
                if not ts:
                    continue
                jf = self.start("Tests", m.pkg.replace("/", "."), m.name.replace(".", "/") + ".py")
                jf.add("public final class Tests {")
                for name, ticks, code, line, _ in ts:
                    jf.add(f"@net.fabricmc.fabric.api.gametest.v1.GameTest(maxTicks = {ticks}, padding = 4)", None, 1)
                    jf.add(f"public void {ident(name)}(net.minecraft.gametest.framework.GameTestHelper t_) {{ {code} }}", line, 1)
                jf.add("}")
                out[f"{m.pkg}/Tests"] = jf

    def mixins(self, out):
        self.mixin_names = {"mixins": [], "client": []}
        path = self.base.replace(".", "/") + "/mixin"
        for i, (target, c) in enumerate(self.d.mixin_classes.items()):
            n = f"{simple(target).replace('.', '_')}Mixin"
            while f"{path}/{n}" in out:
                n += "_"
            jf = self.start(n, self.base + ".mixin", c["module"].name.replace(".", "/") + ".py")
            jf.add(f"@org.spongepowered.asm.mixin.Mixin({java(T('class', target))}.class)", c["line"])
            jf.add(f"public abstract class {n} {{")
            for text, f, s in c["methods"]:
                jf.add(text.rstrip("\n"), s.lineno)
            jf.add("}")
            out[f"{path}/{n}"] = jf
            self.mixin_names["client" if c["client"] else "mixins"].append(n)

    # ------------------------------------------------------------------ metadata and files

    def resources(self, conf, mods=(), jars=()) -> dict[str, bytes]:
        d, j = self.d, lambda x: (json.dumps(x, indent=2, ensure_ascii=False) + "\n").encode()
        extra = {}
        entry = {"main": [f"{self.base}.ModMain"]}
        if self.has_client:
            entry["client"] = [f"{self.base}.ModClient"]
        if d.tests:
            entry["fabric-gametest"] = [f"{m.pkg.replace('/', '.')}.Tests" for m in self.prog.modules.values() if any(t[4] is m for t in d.tests)]
        meta = {"schemaVersion": 1, "id": self.modid, "version": conf.version, "name": self.modname, "description": conf.description, "authors": conf.authors,
                "license": conf.license, "environment": "*", "entrypoints": entry,
                "depends": {"fabricloader": f">={conf.loader}", "minecraft": conf.accepts, "java": ">=25", "fabric-api": "*", **{m: "*" for m in mods}, **conf.depends}}
        if jars:
            meta["jars"] = [{"file": n} for n in jars]
        if conf.homepage:
            meta["contact"] = {"homepage": conf.homepage}
        icon = next((p for p in ("icon.png", f"resources/assets/{self.modid}/icon.png") if (self.root / p).exists()), None)
        if icon:
            extra[f"assets/{self.modid}/icon.png"] = (self.root / icon).read_bytes()
            meta["icon"] = f"assets/{self.modid}/icon.png"
        own = [p.name for p in (self.root / "resources").glob("*.mixins.json")]
        if any(self.mixin_names.values()):
            f = f"{self.modid}.pythonite.mixins.json"
            extra[f] = j({"required": True, "package": self.base + ".mixin", "compatibilityLevel": "JAVA_25", **self.mixin_names, "injectors": {"defaultRequire": 1}})
            own.append(f)
        if own:
            meta["mixins"] = own
        if self.prog.wideners:
            meta["accessWidener"] = f"{self.modid}.accesswidener"
            extra[meta["accessWidener"]] = self.widener().encode()
        if d.python:
            base = f"pythonite-python/{self.modid}/"
            extra[base + "worker.py"] = (HERE / "python/worker.py").read_bytes()
            src = ["from __future__ import annotations\n"]
            for f in d.python:
                seg = textwrap.dedent(" " * f.node.col_offset + ast.get_source_segment(f.module.src, f.node))
                src.append(seg + "\n")
            extra[base + "functions.py"] = "\n\n".join(src).encode()
            extra[base + "requirements.txt"] = "\n".join(conf.requirements).encode()
            helpers = sorted((self.root / "python").glob("*.py"))
            extra[base + "files.txt"] = "\n".join(p.name for p in helpers).encode()
            for p in helpers:
                extra[base + p.name] = p.read_bytes()
        extra["fabric.mod.json"] = j(meta)
        return {**self.assets.finish(), **extra}

    def widener(self):
        return "accessWidener v2 official\n" + "\n".join(sorted(self.prog.wideners)) + "\n"
