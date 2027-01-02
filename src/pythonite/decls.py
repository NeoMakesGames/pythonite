"""Everything written with `mod.`: items, blocks, commands, events, packets, entities and the rest.

Each `mod.x(...)` becomes one line of Java that registers something, plus the JSON files it needs.
"""
from __future__ import annotations

import ast
import json
import copy
import re
import struct

from . import names as N
from .assets import png, Assets, color_for, cube, icon, swirl
from .versions import compare
from . import advancements, liquids, sets, trades, worldgen
from .errors import CompileError, suggest
from .exprs import (BLOCK, BLOCKPOS, Ctx, ENTITYTYPE, HOLDER, IDENT, ITEM, ITEMSTACK, PY, RESULT, STATE, EFFECT, Holder, guard, located)
from .index import (ABSTRACT, BOOL, DOUBLE, FINAL, INT, LIST, LONG, MAP, NULL, OBJECT, PRIVATE, PUBLIC, STATIC, STRING, UNKNOWN, VOID,
                    ClassInfo, Method, T, box, cls, descriptor, erase, java, show, simple)
from .program import (E, Func, Global, Module, Program, TASK, when_function, UClass, camel, erase_var, ident, q, sig, widen_local, listing, empty, optional)
from .scope import analyse

RT, MC = N.RT, N.MC
SERVERPLAYER, PLAYER = MC + "server/level/ServerPlayer", MC + "world/entity/player/Player"
SOURCE = MC + "commands/CommandSourceStack"
ATTR = "net.minecraft.world.entity.ai.attributes.Attributes"
IGNORED = {"typing", "__future__", "dataclasses", "enum", "abc", "collections.abc", "typing_extensions"}
SOUNDS = {"stone": "STONE", "wood": "WOOD", "grass": "GRASS", "gravel": "GRAVEL", "metal": "METAL", "glass": "GLASS", "wool": "WOOL", "sand": "SAND",
          "snow": "SNOW", "slime": "SLIME_BLOCK", "amethyst": "AMETHYST", "deepslate": "DEEPSLATE", "netherite": "NETHERITE_BLOCK"}
KEYS = {"SPACE": "SPACE", "SHIFT": "LSHIFT", "CTRL": "LCONTROL", "ALT": "LALT", "ENTER": "RETURN", "TAB": "TAB", "UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT", "RIGHT": "RIGHT"}


SILK = {"condition": "minecraft:match_tool", "predicate": {"predicates": {"minecraft:enchantments": [{"enchantments": "minecraft:silk_touch", "levels": {"min": 1}}]}}}


# what `on=` of an enchantment can be called: the items, and the slot where it works
ENCHANTABLE = {
    "sword": ("#minecraft:swords", "mainhand"), "axe": ("#minecraft:axes", "mainhand"), "pickaxe": ("#minecraft:pickaxes", "mainhand"),
    "shovel": ("#minecraft:shovels", "mainhand"), "hoe": ("#minecraft:hoes", "mainhand"), "spear": ("#minecraft:spears", "mainhand"),
    "melee": ("#minecraft:enchantable/melee_weapon", "mainhand"), "tool": ("#minecraft:enchantable/mining", "mainhand"),
    "bow": ("#minecraft:enchantable/bow", "mainhand"), "crossbow": ("#minecraft:enchantable/crossbow", "mainhand"),
    "trident": ("#minecraft:enchantable/trident", "mainhand"), "mace": ("#minecraft:enchantable/mace", "mainhand"),
    "fishing_rod": ("#minecraft:enchantable/fishing", "mainhand"),
    "armor": ("#minecraft:enchantable/armor", "armor"), "helmet": ("#minecraft:enchantable/head_armor", "head"),
    "chestplate": ("#minecraft:enchantable/chest_armor", "chest"), "leggings": ("#minecraft:enchantable/leg_armor", "legs"),
    "boots": ("#minecraft:enchantable/foot_armor", "feet"), "anything": ("#minecraft:enchantable/durability", "any"),
}
SLOTS = ["mainhand", "offhand", "hand", "head", "chest", "legs", "feet", "armor", "any"]


def per_level(x) -> dict:
    """x at level 1, twice x at level 2, and so on."""
    return {"type": "minecraft:linear", "base": float(x), "per_level_above_first": float(x)}


def old_loot(x):
    """A piece of a loot table, written the way Minecraft wanted it before 26.3."""
    if isinstance(x, list):
        return [old_loot(v) for v in x]
    if not isinstance(x, dict):
        return x
    out = {}
    for k, v in x.items():
        if k == "condition":
            out["conditions"] = [SILK if v == "minecraft:tool/can_silk_touch" else {"condition": v["type"]}]
        elif k == "modifier":
            out["functions"] = [{"function": f["type"], **{a: b for a, b in f.items() if a != "type"}} for f in v]
        else:
            out[k] = old_loot(v)
    return out


class Step:
    """One top-level line of a file, compiled to Java that runs when the mod starts."""
    def __init__(self, module, node, must_be_common=None):
        self.module, self.node, self.lines, self.uses, self.common, self.client = module, node, [], [], must_be_common, False


class TopNode:
    """Lets a single top-level statement be compiled like a function body."""
    returns = None
    name = "this line"

    def __init__(self, body):
        self.body = body


# what the game itself brews from an awkward potion, and more from water
AWKWARD_REAGENTS = {"blaze_powder", "breeze_rod", "cobweb", "fermented_spider_eye", "ghast_tear", "glistering_melon_slice", "golden_carrot", "magma_cream",
                    "phantom_membrane", "pufferfish", "rabbit_foot", "slime_block", "spider_eye", "stone", "sugar", "turtle_helmet"}
WATER_REAGENTS = {"nether_wart", "redstone", "glowstone_dust"}


class Args:
    """Reads the arguments of a mod.x(...) call, with good errors."""

    def __init__(self, decls, ctx, node, kw, positional, what):
        self.d, self.ctx, self.node, self.what = decls, ctx, node, what
        self.kw = dict(kw)
        if len(node.args) > len(positional):
            raise CompileError(f"{what} takes at most {len(positional)} unnamed argument{'s' * (len(positional) != 1)}", node, f"name the others, for example {what}(..., name=\"...\")")
        for a, p in zip(node.args, positional):
            self.kw[p] = a
        self.known = set(positional)

    def node_of(self, k):
        self.known.add(k)
        return self.kw.get(k)

    def const(self, k, kind, default=None):
        """A value that must be known while building."""
        n = self.node_of(k)
        if n is None or isinstance(n, ast.Constant) and n.value is None:
            return default
        return self.d.const(self.ctx, n, kind, k)

    def code(self, k, t, default):
        n = self.node_of(k)
        return default if n is None else self.ctx.coerce(self.ctx.expr(n, t), t, n, f"`{k}`")

    def done(self, why=None):
        for k, v in self.kw.items():
            if k not in self.known:
                if why:
                    raise CompileError(f"`{k}` {why}", v)
                raise CompileError(f"{self.what} has no option `{k}`", v, suggest(k, self.known) or "options: " + ", ".join(sorted(self.known)))


class Decls:
    def __init__(self, prog: Program, assets: Assets, testing=False):
        self.p, self.a, self.ix, self.testing = prog, assets, prog.index, testing
        prog.decls = self
        self.modid = prog.modid
        self.steps: list[Step] = []
        self.done: dict = {}          # id(call node) -> E, so nothing is registered twice
        self.naming: dict = {}        # id(call node) -> name of the variable it is assigned to
        self.ids: dict = {}           # Java code -> "mod:name"
        self.taken: dict = {}
        self.stacks: dict = {}        # "mod:name" -> how many fit in a slot
        self.handlers: set = set()    # (variable, handler) pairs, known before items are made
        self.tabs: dict[str, str] = {}
        self.channels: list = []
        self.python: list[Func] = []
        self.tests: list = []
        self.goal_factories: dict = {}   # Java code of a @mod.goal -> the function behind shout(self)
        self.goal_needs: dict = {}       # the same -> parameters without a default, after the creature
        self.java_files: dict[str, str] = {}
        self.mixin_classes: dict[str, dict] = {}
        self.fields: dict = {}        # extra static fields: (module, name) -> T
        self.client_steps: list = []
        self.game = None              # the game's JSON files, read when needed
        self.biomes: set = set()      # "mod:name" of each mod.biome
        self.lands: dict = {}         # "mod:biome" -> (Java for its shape, or None; its layers, or None)
        self.dimensions: set = set()  # and of each mod.dimension
        self.advancements: set = set()  # and of each mod.advancement
        self.blocks: dict = {}         # "mod:name" -> what a slab, a door and so on of it need to know
        self.entities: dict = {}      # class -> "mod:name" of each @mod.entity
        self.homes: dict = {}          # "mod:dimension" -> the biomes of that dimension
        self.copies: dict = {}         # "mod:biome" -> the copies of it that dimensions made
        self.patches: set = set()      # "mod:name" of each mod.scatter
        self.structures: set = set()   # and of each mod.structure
        self.liquids: set = set()     # and of each mod.liquid
        self.placed: dict = {}         # name -> ("structure" or "scatter", its where=, or None) of what grows somewhere
        self.listed: dict = {}         # name -> the biomes that list it
        self.active: list[Ctx] = []

    # ================================================================== reading files

    def load(self, modules: dict):
        for m in modules.values():
            for s in m.tree.body:
                self.guarded(m, s, lambda: self.scan(m, s))
        for m in modules.values():
            for s in m.tree.body:
                self.guarded(m, s, lambda: self.compile_top(m, s))

    def guarded(self, m, s, fn):
        try:
            fn()
        except CompileError as e:
            self.p.report(e, m, s)

    def scan(self, m: Module, s):
        """First pass: which names exist."""
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            self.do_import(m, s)
        elif isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for x in ast.walk(s):
                if isinstance(x, (ast.Yield, ast.YieldFrom)):
                    raise CompileError("generators (yield) are not supported", x, "return a list instead")
            f = Func(s.name, s, m, static=True, is_async=isinstance(s, ast.AsyncFunctionDef), jname=m.unique(s.name))
            s.func = f
            m.funcs[s.name] = f
            for d in s.decorator_list:
                if isinstance(d, ast.Name) and d.id == "python":
                    f.python = True
                k = getattr(d.func if isinstance(d, ast.Call) else d, "attr", "")
                if k in ("server_call", "client_call"):
                    f.remote = k
                if k.startswith("on_") and isinstance(getattr(d.func if isinstance(d, ast.Call) else d, "value", None), ast.Name):
                    self.handlers.add((d.value.id if not isinstance(d, ast.Call) else d.func.value.id, k))
                if self.mod_part(m, d)[0] in ("item", "block", "effect", "enchantment", "key", "container", "goal", "advancement"):
                    del m.funcs[s.name]     # the name now means the item, not the function
                    g = m.globals[s.name] = Global(s.name, s, m, jname=m.unique(s.name))
                    g.func = f
                    if self.mod_part(m, d)[0] == "goal":
                        self.goal_funcs(m, s, d, g)
        elif isinstance(s, ast.ClassDef):
            c = UClass(s.name, s, m)
            c.info = ClassInfo(c.jname, PUBLIC, user=c)
            m.classes[s.name] = c
            for d in s.decorator_list:
                k = self.mod_part(m, d)[0]
                c.config = c.config or k == "config"
                c.dataclass = c.dataclass or k == "packet"
            self.ix.add(c.info)
        elif isinstance(s, (ast.Assign, ast.AnnAssign)):
            v = s.value
            ts = s.targets if isinstance(s, ast.Assign) else [s.target]
            if isinstance(v, ast.Call) and getattr(v.func, "id", "") == "Mod":
                if "Mod" not in m.names:
                    raise CompileError("`Mod` is not defined", s, "add `from pythonite import *` at the top")
                m.is_mod.add(ts[0].id)
                if v.args and getattr(v.args[0], "value", None) != self.modid:
                    raise CompileError(f"the mod id here does not match pythonite.toml, which says \"{self.modid}\"", v, "write just `mod = Mod()`")
                return
            for t in ts:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store) and x.id not in m.globals:
                        m.globals[x.id] = Global(x.id, s, m, jname=m.unique(x.id))
            if len(ts) == 1 and isinstance(ts[0], ast.Name) and isinstance(v, ast.Call):
                self.naming[id(v)] = ts[0].id.lower()

    def mod_part(self, m, d):
        """('item', call node or None) for @mod.item / @mod.item(...)."""
        call = d if isinstance(d, ast.Call) else None
        t = d.func if call else d
        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and self.is_mod(m, t.value.id):
            return t.attr, call
        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Attribute) and t.value.attr == "on" and isinstance(t.value.value, ast.Name) and self.is_mod(m, t.value.value.id):
            return "on." + t.attr, call
        return None, call

    def is_mod(self, m, name):
        e = m.names.get(name)
        return name in m.is_mod or e is not None and e.kind == "from" and e.data[1] in e.data[0].is_mod

    def do_import(self, m: Module, s):
        if isinstance(s, ast.Import):
            for a in s.names:
                if a.name in IGNORED:
                    continue
                if a.name in N.MODULES:
                    m.names[a.asname or a.name] = E("", UNKNOWN, "module", N.MODULES[a.name])
                elif a.name in self.p.modules:
                    m.names[a.asname or a.name] = E("", UNKNOWN, "pkg", a.name)
                else:
                    self.import_java(m, a.name.replace(".", "/"), a.asname or a.name.split(".")[0], s, bool(a.asname), a.name)
            return
        base = s.module or ""
        if s.level:
            up = m.name.split(".")[:-s.level]
            base = ".".join(up + ([base] if base else []))
        if base in IGNORED and not s.level:
            return
        for a in s.names:
            as_ = a.asname or a.name
            sub = f"{base}.{a.name}".lstrip(".")
            if base == "pythonite":
                self.import_api(m, a.name, as_, s)
            elif sub in self.p.modules:
                m.names[as_] = E("", UNKNOWN, "pkg", sub)
            elif base in self.p.modules:
                m2 = self.p.modules[base]
                if a.name == "*":
                    for k in [*m2.globals, *m2.funcs, *m2.classes, *m2.is_mod] or [x for y in m2.tree.body for x in names_in(y)]:
                        m.names[k] = E("", UNKNOWN, "from", (m2, k))
                else:
                    m.names[as_] = E("", UNKNOWN, "from", (m2, a.name))
            elif base in N.MODULES:
                m.names[as_] = Ctx(self.p, m).static_attr(E("", UNKNOWN, "module", N.MODULES[base]), a.name, s)
            elif a.name == "*":
                pkg = base.replace(".", "/")
                if not self.ix.package_exists(pkg):
                    self.no_module(base, s)
                for c in self.ix.package_classes(pkg):
                    m.names.setdefault(simple(c), E("", UNKNOWN, "class", c))
            else:
                self.import_java(m, base.replace(".", "/") + "/" + a.name, as_, s, True, base)

    def import_api(self, m, name, as_, s):
        if name == "*":
            for k in [*N.TYPES, *N.FUNCTIONS, *N.SPECIAL]:
                self.import_api(m, k, k, s)
        elif name in N.TYPES:
            m.names[as_] = E("", UNKNOWN, "class", N.TYPES[name])
        elif name in N.FUNCTIONS:
            m.names[as_] = E("", UNKNOWN, "func", ("static", *N.FUNCTIONS[name]))
        elif name in N.SPECIAL:
            m.names[as_] = E("", UNKNOWN, "special", name)
        else:
            raise CompileError(f"pythonite has no `{name}`", s, suggest(name, [*N.TYPES, *N.FUNCTIONS, *N.SPECIAL]) or self.p.import_hint(name))

    def import_java(self, m, path, as_, s, direct, shown):
        for p in (path, "$".join(path.rsplit("/", 1))):
            if self.ix.get(p):
                m.names[as_] = E("", UNKNOWN, "class", p) if direct else E("", UNKNOWN, "pkg", path.split("/")[0])
                return
        if self.ix.package_exists(path):
            m.names[as_] = E("", UNKNOWN, "pkg", path if direct else path.split("/")[0])
            return
        pkg, _, name = path.rpartition("/")
        if pkg and self.ix.package_exists(pkg):
            raise CompileError(f"there is no `{name}` in {pkg.replace('/', '.')}", s, suggest(name, [simple(c) for c in self.ix.package_classes(pkg)]) or self.p.import_hint(name))
        if self.ix.get(pkg):
            raise CompileError(f"{simple(pkg)} has no class `{name}` inside it", s)
        self.no_module(shown, s, name)

    def no_module(self, name, s, cls_=None):
        root = name.split(".")[0]
        if root in ("net", "com", "org", "java", "it", "io"):
            raise CompileError(f"there is no package {name}", s, self.p.import_hint(cls_) if cls_ else None)
        raise CompileError(f"`{name}` can't be imported here", s, "Python packages run in real Python: import it inside a function marked @python. For your own files, check the name.")

    # ================================================================== top-level lines

    def compile_top(self, m: Module, s):
        if isinstance(s, (ast.Import, ast.ImportFrom, ast.Pass)) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
            return
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return self.compile_function(m, s)
        if isinstance(s, ast.ClassDef):
            return self.compile_class(m, s)
        if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id in m.is_mod:
            return
        if isinstance(s, ast.If) and isinstance(s.test, ast.Compare) and getattr(s.test.left, "id", "") == "__name__":
            return
        st = Step(m, s)
        self.steps.append(st)
        b = self.p.Body(self.p, m, None, None)
        b.fn = Func("this line", TopNode([s]), m, static=True)
        b.uses, b.top_level, b.step = st.uses, True, st
        b.scope = analyse([s])
        for g in m.globals:
            b.scope.vars.pop(g, None)
        b.fixpoint(b.fn.node, lambda: None)
        st.lines = [(0, p, s.lineno) for p in b.pro] + b.lines
        if b.throws:
            st.lines = guard(st.lines)

    def ensure_global(self, g: Global):
        """Works out the type of a file-level variable."""
        if g.type is not None or g.e is not None:
            return
        if g.busy:
            raise CompileError(f"`{g.name}` is used before it has a value", g.node)
        g.busy = True
        try:
            s = g.node
            if hasattr(g, "func"):
                k, call = next(x for x in (self.mod_part(g.module, d) for d in s.decorator_list) if x[0] in ("item", "block", "effect", "enchantment", "key", "container", "goal", "advancement"))
                g.type = {"item": cls(RT + "EasyItem"), "block": cls(RT + "EasyBlock"), "effect": cls(HOLDER, cls(EFFECT)), "enchantment": cls(RT + "EasyEnchantment"), "key": cls(MC + "client/KeyMapping"), "container": cls(RT + "EasyContainer$Kind"), "goal": cls(RT + "Goals$Kind"), "advancement": cls(advancements.KIND)}[k]
                if k in ("container", "goal"):
                    return
                self.ids[f"\x03{g.module.name}:{g.jname}\x04"] = f"{self.modid}:{call.args[0].value if isinstance(call, ast.Call) and call.args and isinstance(call.args[0], ast.Constant) else g.name.lower()}"
                return
            if isinstance(s, ast.AnnAssign):
                g.type = self.p.ann(s.annotation, g.module)
                return
            c = Ctx(self.p, g.module)
            t = s.targets[0]
            if isinstance(t, ast.Name):
                e = c.expr(s.value)
                if e.kind == "class":
                    g.e = e
                    return
                if e.kind == "func":
                    raise CompileError(f"`{g.name}` needs a type hint", s, f"{g.name}: Callable[[int], int] = ... , or use def")
                gt = widen_local(c.value(s.value).type)
                self.ids.setdefault(f"\x03{g.module.name}:{g.jname}\x04", self.ids.get(e.code))
            else:
                b = self.p.Body(self.p, g.module, None, None)
                whole = None if isinstance(s.value, ast.Tuple) else c.value(s.value)
                ps = [c.value(x) for x in s.value.elts] if whole is None else b.parts(whole, len(t.elts), s)
                for i, x in enumerate(t.elts):
                    if getattr(x, "id", "") == g.name:      # HELMET, CHEST, LEGS, BOOTS = mod.armor(...)
                        self.ids.setdefault(f"\x03{g.module.name}:{g.jname}\x04", self.ids.get(ps[i].code if whole is None else f"{whole.code}/{i}"))
                gt = next(widen_local(p.type) for x, p in zip(t.elts, ps) if getattr(x, "id", "") == g.name)
            if gt.kind in ("null", "unknown") or any(a.kind == "unknown" for a in gt.args):
                ex = {LIST: "list[str]", MAP: "dict[str, int]"}.get(gt.name, "Player | None")
                raise CompileError(f"`{g.name}` needs a type hint", s, f"for example {g.name}: {ex} = ...")
            g.type = gt
        finally:
            g.busy = False

    # ================================================================== mod.x

    CALLS = ("item", "block", "food", "sword", "pickaxe", "axe", "shovel", "hoe", "armor", "tool_material", "sound", "tab", "data", "shaped",
             "shapeless", "smelt", "tag", "ore", "id", "loot", "potion", "dimension", "biome", "portal", "trade", "advancement", "enchantment", "plant", "scatter", "structure", "liquid", *sets.KINDS, "block_set")
    DECORATORS = ("item", "block", "command", "key", "hud", "every", "config", "packet", "server_call", "client_call", "test", "effect", "enchantment", "entity", "container", "goal", "on", "advancement")

    def mod_attr(self, ctx, name, n) -> E:
        if name in self.CALLS:
            return E("", UNKNOWN, "decl", lambda c, node, kw, want: self.call(c, name, node, kw))
        if name in self.DECORATORS:
            raise CompileError(f"mod.{name} is used as a decorator", n, f"write @mod.{name} on the line above a function or class")
        raise CompileError(f"mod has no `{name}`", n, suggest(name, [*self.CALLS, *self.DECORATORS]) or "it has: " + ", ".join(sorted({*self.CALLS, *self.DECORATORS})))

    def call(self, ctx, name, node, kw) -> E:
        k = getattr(node, "origin", id(node))
        if k in self.done:
            if isinstance(self.done[k], CompileError):
                raise self.done[k]
            return self.done[k]
        c = ctx
        while c.parent:
            c = c.parent
        if name != "id" and c.func is not None and not isinstance(c.func.node, TopNode):
            raise CompileError(f"mod.{name}(...) must be at the top level of a file, not inside a function", node, "the game only accepts new content while it starts")
        try:
            r = getattr(self, "m_" + name)(ctx, node, kw)
        except CompileError as e:
            self.done[k] = e.at(node)
            raise
        if name != "id":
            self.done[k] = r
        return r

    def const(self, ctx, n, kind, what):
        """Evaluates something that must be known while building."""
        if kind == "list":
            if not isinstance(n, (ast.List, ast.Tuple)):
                raise CompileError(f"`{what}` should be a list, written out here", n)
            return n.elts
        if isinstance(n, ast.Name) and n.id in ctx.mod.globals:
            s = ctx.mod.globals[n.id].node
            if isinstance(s, ast.Assign):
                return self.const(ctx, s.value, kind, what)
        if kind == "dict":
            if not isinstance(n, ast.Dict):
                raise CompileError(f"`{what}` should be a dict, written out here", n)
            return n
        v = ctx.value(n).const
        ok = {"str": str, "int": int, "float": (int, float), "bool": bool}[kind]
        if v is None or not isinstance(v, ok) or kind != "bool" and isinstance(v, bool):
            raise CompileError(f"`{what}` must be {dict(str='text', int='a whole number', float='a number', bool='True or False')[kind]}, written directly here", n, "it is needed while the mod is being built, so it can't be calculated")
        return v

    def path_name(self, a: Args, node, kind="name"):
        """The registry name: given, or taken from the variable."""
        n = a.const("id", "str") or self.naming.get(id(node)) or self.naming.get(getattr(node, "origin", None))
        if n is None:
            raise CompileError(f"{a.what} needs an id", node, f"for example {a.what}(\"ruby\"), or RUBY = {a.what}()")
        return self.check_id(n, node)

    def check_id(self, n, node):
        if not re.fullmatch(r"[a-z0-9_./-]+", n):
            raise CompileError(f"\"{n}\" can't be used as an id", node, f"use small letters, numbers and _ : \"{re.sub(r'[^a-z0-9_]+', '_', n.lower()).strip('_') or 'my_item'}\"")
        return n

    def claim(self, kind, name, node):
        if (kind, name) in self.taken:
            raise CompileError(f"there are two {kind}s called \"{name}\"", node, "each one needs its own id")
        self.taken[kind, name] = node

    @staticmethod
    def title(name):
        return name.rsplit("/", 1)[-1].replace("_", " ").title()

    def ref(self, ctx, n, what="this", tags=True) -> str:
        """The id of an item or block mentioned in a recipe: RUBY, Items.STICK, "stick" or "#planks"."""
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = n.value
            if v.startswith("#") and tags:
                return "#" + (v[1:] if ":" in v else "minecraft:" + v[1:])
            v = v if ":" in v else "minecraft:" + v
            if v.startswith("minecraft:") and v[10:] not in self.ix.ids["item"] | self.ix.ids["block"]:
                raise CompileError(f"there is no item \"{v}\"", n, suggest(v[10:], self.ix.ids["item"]))
            return v
        e = ctx.value(n)
        if self.ids.get(e.code) in self.advancements and e.type.name == advancements.KIND:
            raise CompileError(f"{what} should be an item or block, not an advancement", n)
        if e.code.endswith(".bucket") and self.ids.get(e.code[:-7]) in self.liquids:
            return self.ids[e.code[:-7]] + "_bucket"
        if self.ids.get(e.code):
            return self.ids[e.code]
        r = re.fullmatch(r"net\.minecraft\.world\.(?:item\.Items|level\.block\.Blocks)\.(\w+)", e.code)
        if r:
            return "minecraft:" + r[1].lower()
        raise CompileError(f"{what} should be an item or block", n, 'use one of yours, Items.STICK, or an id such as "stick"')

    # ------------------------------------------------------------------ items

    def m_id(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["path"], "mod.id")
        return E(f"pythonite.rt.Mods.id({a.code('path', STRING, None)})", cls(IDENT))

    def m_food(self, ctx, node, kw):
        kw = {**kw}
        if "food" not in kw:
            kw["food"] = located(ast.Constant(4), node)
        return self.m_item(ctx, node, kw, "mod.food")

    def item_props(self, a: Args, name):
        """Options shared by every kind of item. Returns (properties code, fields to set, tab)."""
        p, after = [], []
        if (v := a.const("max_count", "int")) is not None:
            if not 1 <= v <= 99:
                raise CompileError("`max_count` must be from 1 to 99", a.kw["max_count"])
            p.append(f"p.stacksTo({v});")
        food = a.node_of("food")
        if food is not None:
            f = {"nutrition": 0, "saturation": 0.6, "always": False}
            if isinstance(food, ast.Call) and getattr(food.func, "id", "") == "Food":
                fa = Args(self, a.ctx, food, {k.arg: k.value for k in food.keywords}, ["nutrition", "saturation"], "Food")
                f = {"nutrition": fa.const("nutrition", "int", 4), "saturation": fa.const("saturation", "float", 0.6), "always": fa.const("always_edible", "bool", False)}
                fa.done()
            else:
                f["nutrition"] = self.const(a.ctx, food, "int", "food")
            p.append(f"p.food(new net.minecraft.world.food.FoodProperties.Builder().nutrition({f['nutrition']}).saturationModifier({float(f['saturation'])}f){'.alwaysEdible()' if f['always'] else ''}.build());")
        if (v := a.const("durability", "int")) is not None:
            p.append(f"p.durability({v});")
        self.stacks[f"{self.modid}:{name}"] = 1 if v is not None else a.const("max_count", "int", 64)
        if (n := a.node_of("rarity")) is not None:
            p.append(f"p.rarity({a.ctx.coerce(a.ctx.expr(n), cls(MC + 'world/item/Rarity'), n, '`rarity`')});")
        if a.const("fireproof", "bool", False):
            p.append("p.fireResistant();")
        if (v := a.const("enchantability", "int")) is not None:
            p.append(f"p.enchantable({v});")
        for flag in ("glint",):
            if a.const(flag, "bool", False):
                after.append("i.glint = true;")
        if (v := a.const("cooldown", "float")) is not None:
            after.append(f"i.cooldown = {float(v)};")
        tip = a.node_of("tooltip")
        if tip is not None:
            lines = tip.elts if isinstance(tip, (ast.List, ast.Tuple)) else [tip]
            after.append(f"i.tooltip = java.util.List.of({', '.join(a.ctx.coerce(a.ctx.expr(x), cls(MC + 'network/chat/Component'), x) for x in lines)});")
        for t in a.const("tags", "list", ()):
            self.a.tag(self.tag_path("item", self.const(a.ctx, t, "str", "tags")), f"{self.modid}:{name}")
        tab = a.const("tab", "str", "main")
        if ":" not in tab:
            if tab != "main" and tab not in self.tabs and tab not in self.known_tabs():
                raise CompileError(f"there is no tab \"{tab}\"", a.kw["tab"], f"make one with mod.tab(\"{tab}\"), or use a game tab such as \"minecraft:combat\"")
            self.tabs.setdefault(tab, None)
        return " ".join(p), after, q(tab)

    def known_tabs(self):
        return {getattr(x.args[0], "value", None) for m in self.p.modules.values() for x in ast.walk(m.tree) if isinstance(x, ast.Call) and getattr(x.func, "attr", "") == "tab" and x.args}

    def tag_path(self, kind, t):
        t = t.lstrip("#")
        ns, _, p = t.rpartition(":")
        return f"{ns or 'minecraft'}:{kind}/{p}"

    def look(self, a: Args, name, shape="gem", handheld=False):
        """Name, texture and model of an item."""
        self.a.lang[f"item.{self.modid}.{name}"] = a.const("name", "str") or self.title(name)
        if shape == "gem" and {"wand", "staff", "rod", "scepter", "stick"} & set(name.split("_")):
            shape, handheld = "rod", True
        color = a.const("color", "int", color_for(name))
        tex = a.const("texture", "str", name)
        model = self.a.own_model(a.const("model", "str"), name)
        self.a.item_model(name, None if model else self.a.texture("item", tex, lambda: icon(name, color, shape)), handheld, model)

    def m_item(self, ctx, node, kw, what="mod.item", name=None, make="pythonite.rt.EasyItem::new", t=None, props="", shape="gem", tail=()):
        a = Args(self, ctx, node, kw, ["id"], what)
        t = t or cls(RT + "EasyItem")
        name = name or self.path_name(a, node)
        self.claim("item", name, node)
        p, after, tab = self.item_props(a, name)
        self.look(a, name, shape, shape == "tool")
        a.done()
        after = [*after, *tail]
        if after and not self.ix.is_sub(t, RT + "EasyItem"):
            raise CompileError("glint, cooldown and tooltip are only for simple items", node, "in your own class, override is_foil, append_hover_text or use")
        if shape == "tool":
            self.stacks[f"{self.modid}:{name}"] = 1
        if after:
            make = f"p0 -> {{ var i = {make.replace('::new', '')}; {' '.join(after)} return i; }}" if "::new" not in make else f"p0 -> {{ var i = new {make[:-5]}(p0); {' '.join(after)} return i; }}"
        code = f"pythonite.rt.Mods.item({q(name)}, {tab}, p -> {{ {props}{p} }}, {make})"
        self.ids[code] = f"{self.modid}:{name}"
        return E(code, t)

    def tool(self, ctx, node, kw, kind):
        a = Args(self, ctx, node, kw, ["id"], f"mod.{kind}")
        mat = a.node_of("material")
        base = {"sword": (3, -2.4), "pickaxe": (1, -2.8), "axe": (5, -3.0), "shovel": (1.5, -3.0), "hoe": (0, -1.0)}[kind]
        dmg, spd = a.const("damage", "float", base[0]), a.const("speed", "float", base[1])
        code = "net.minecraft.world.item.ToolMaterial.IRON" if mat is None else ctx.coerce(ctx.expr(mat), cls(MC + "world/item/ToolMaterial"), mat, "`material`")
        kw = {k: v for k, v in kw.items() if k not in ("material", "damage", "speed")}
        n = self.path_name(a, node)
        self.a.tag(f"minecraft:item/{kind}s", f"{self.modid}:{n}")
        return self.m_item(ctx, node, kw, f"mod.{kind}", props=f"p.{kind}({code}, {float(dmg)}f, {float(spd)}f); ", shape="tool")

    m_sword = lambda self, c, n, k: self.tool(c, n, k, "sword")
    m_pickaxe = lambda self, c, n, k: self.tool(c, n, k, "pickaxe")
    m_axe = lambda self, c, n, k: self.tool(c, n, k, "axe")
    m_shovel = lambda self, c, n, k: self.tool(c, n, k, "shovel")
    m_hoe = lambda self, c, n, k: self.tool(c, n, k, "hoe")

    def m_tool_material(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.tool_material")
        n = self.path_name(a, node)
        like = a.const("mines_like", "str", "diamond")
        if like not in ("wood", "stone", "copper", "iron", "gold", "diamond", "netherite"):
            raise CompileError(f"no material \"{like}\"", a.kw["mines_like"], "use wood, stone, copper, iron, gold, diamond or netherite")
        vals = a.const("durability", "int", 1000), float(a.const("speed", "float", 8)), float(a.const("damage", "float", 3)), a.const("enchantability", "int", 12)
        self.repair(ctx, a, n)
        a.done()
        return E(f"pythonite.rt.Mods.toolMaterial({q(like)}, {', '.join(map(str, vals))}, {q('repairs_' + n)})", cls(MC + "world/item/ToolMaterial"))

    def repair(self, ctx, a, n):
        r = a.node_of("repair")
        self.a.tag(f"item/repairs_{n}", *([self.ref(ctx, r, "`repair`")] if r is not None else []))

    def m_armor(self, ctx, node, kw):
        """Four pieces at once; the result is a tuple (helmet, chestplate, leggings, boots)."""
        a = Args(self, ctx, node, kw, ["id"], "mod.armor")
        n = self.path_name(a, node)
        d = [self.const(ctx, x, "int", "defense") for x in a.const("defense", "list", ())] or [3, 8, 6, 3]
        if len(d) != 4:
            raise CompileError("`defense` needs four numbers: helmet, chestplate, leggings, boots", a.kw["defense"])
        color = a.const("color", "int", color_for(n))
        title = a.const("name", "str") or self.title(n)
        mat = (f"pythonite.rt.Mods.armorMaterial({q(n)}, {a.const('durability', 'int', 33)}, {', '.join(map(str, d))}, {a.const('enchantability', 'int', 10)}, "
               f"{float(a.const('toughness', 'float', 0))}, {float(a.const('knockback_resistance', 'float', 0))}, {q('repairs_' + n)})")
        self.repair(ctx, a, n)
        tab = a.const("tab", "str", "main")
        self.tabs.setdefault(tab, None) if ":" not in tab else None
        a.done()
        layers = {}
        for layer in ("humanoid", "humanoid_leggings"):
            t = self.a.texture(f"entity/equipment/{layer}", n if layer == "humanoid" else n + "_leggings", lambda: armor_sheet(color))
            layers[layer] = [{"texture": t.replace(f"entity/equipment/{layer}/", "")}]
        self.a.asset(f"equipment/{n}", {"layers": layers})
        parts, ids = [], []
        for piece, tag in (("helmet", "head"), ("chestplate", "chest"), ("leggings", "leg"), ("boots", "foot")):
            nm = f"{n}_{piece}"
            self.claim("item", nm, node)
            self.stacks[f"{self.modid}:{nm}"] = 1
            self.a.lang[f"item.{self.modid}.{nm}"] = f"{title} {piece.title()}"
            self.a.item_model(nm, self.a.texture("item", nm, lambda: icon(nm, color, "armor")))
            self.a.tag(f"minecraft:item/{tag}_armor", f"{self.modid}:{nm}")
            parts.append(f"pythonite.rt.Mods.item({q(nm)}, {q(tab)}, p -> p.humanoidArmor(m_, net.minecraft.world.item.equipment.ArmorType.{piece.upper()}), pythonite.rt.EasyItem::new)")
        it = cls(RT + "EasyItem")
        code = f"{PY}.<pythonite.rt.Py.T4<{', '.join([java(it)] * 4)}>>run(() -> {{ var m_ = {mat}; return new {PY}.T4<>({', '.join(parts)}); }})"
        for i, piece in enumerate(("helmet", "chestplate", "leggings", "boots")):
            self.ids[f"{code}/{i}"] = f"{self.modid}:{n}_{piece}"
        return E(code, cls(RT + "Py$T4", it, it, it, it))

    # ------------------------------------------------------------------ blocks

    def stand_in_cube(self, name):
        return cube(name, color_for(name))

    def m_block(self, ctx, node, kw, cname=None, plant=False):
        a = Args(self, ctx, node, kw, ["id"], "mod.block")
        n = self.path_name(a, node) if cname is None else cname[0]
        self.claim("block", n, node)
        self.claim("item", n, node)
        rid = f"{self.modid}:{n}"
        hard = float(a.const("hardness", "float", 0 if plant else 1.5))
        p = [f"p.strength({hard}f, {float(a.const('resistance', 'float', hard))}f);"]
        tool, level = a.const("tool", "str"), a.const("level", "str")
        if tool:
            if tool not in ("pickaxe", "axe", "shovel", "hoe"):
                raise CompileError(f"no tool \"{tool}\"", a.kw["tool"], "use pickaxe, axe, shovel or hoe")
            self.a.tag(f"minecraft:block/mineable/{tool}", rid)
        if level:
            if level not in ("stone", "iron", "diamond"):
                raise CompileError(f"no tool level \"{level}\"", a.kw["level"], "use stone, iron or diamond")
            self.a.tag(f"minecraft:block/needs_{level}_tool", rid)
        if a.const("needs_tool", "bool", level is not None):
            p.append("p.requiresCorrectToolForDrops();")
        if (v := a.const("light", "int")) is not None:
            p.append(f"p.lightLevel(s -> {v});")
        snd = a.const("sound", "str", "grass" if plant else "stone")
        if snd not in SOUNDS:
            raise CompileError(f"no block sound \"{snd}\"", a.kw["sound"], "use " + ", ".join(SOUNDS))
        if self.before("26.4"):
            p.append(f"p.sound(net.minecraft.world.level.block.SoundType.{SOUNDS[snd]});")
        else:
            p.append(f"p.sound(net.minecraft.world.level.block.sounds.BlockSoundSets.{SOUNDS[snd].replace('AMETHYST', 'AMETHYST_BLOCK')});")
        glass = False if plant else a.const("transparent", "bool", False)
        if glass or plant:
            p.append("p.noOcclusion();")
        if plant or not a.const("solid", "bool", True):
            p.append("p.noCollision();")
        var = next((g.name for g in ctx.mod.globals.values() if g.node is not None and getattr(g.node, "value", None) is node), None) or (cname[1] if cname else None)
        if (var, "on_random_tick") in self.handlers:
            p.append("p.randomTicks();")
        for t in a.const("tags", "list", ()):
            self.a.tag(self.tag_path("block", self.const(ctx, t, "str", "tags")), rid)
        # look
        self.a.lang[f"block.{self.modid}.{n}"] = a.const("name", "str") or self.title(n)
        color, ore, tex = a.const("color", "int", color_for(n)), "ore" in n.split("_"), a.node_of("texture")
        pic = lambda name: self.a.texture("block", name, lambda: cube(name, color, ore, glass))
        force = lambda t: {"force_translucent": True, "sprite": t} if glass else t
        model = None if plant else self.a.own_model(a.const("model", "str"), n)
        faces = None          # the pictures of its sides, for slabs, stairs and so on
        if plant:
            name = self.const(ctx, tex, "str", "texture") if tex is not None else n
            picture = self.a.texture("block", name, lambda: icon(name, color, "flower"))
            self.a.asset(f"models/block/{n}", {"parent": "minecraft:block/cross", "textures": {"cross": picture}})
            model = f"{self.modid}:block/{n}"
        elif model is None:
            if isinstance(tex, ast.Dict):
                d = {k.value: self.const(ctx, v, "str", "texture") for k, v in zip(tex.keys, tex.values)}
                if "side" not in d or set(d) - {"side", "top", "bottom"}:
                    raise CompileError('`texture` needs "side", and can have "top" and "bottom"', tex)
                faces = {k: force(pic(d.get(k, d["side"]))) for k in ("side", "top", "bottom")}
                self.a.asset(f"models/block/{n}", {"parent": "minecraft:block/cube_bottom_top", "textures": faces})
            else:
                one = force(pic(self.const(ctx, tex, "str", "texture") if tex is not None else n))
                faces = dict.fromkeys(("side", "top", "bottom"), one)
                self.a.asset(f"models/block/{n}", {"parent": "minecraft:block/cube_all", "textures": {"all": one}})
            model = f"{self.modid}:block/{n}"
        self.a.asset(f"blockstates/{n}", {"variants": {"": {"model": model}}})
        if plant:
            self.a.item_model(n, picture)      # flat in the hand, as flowers are
        else:
            self.a.item_model(n, None, model=model)
        # drops
        d = a.node_of("drops")
        if isinstance(d, ast.Constant) and d.value is None:
            p.append("p.noLootTable();")
        else:
            item = rid if d is None else self.ref(ctx, d, "`drops`", False)
            count = a.const("drop_count", "int", 1)
            entry = {"type": "minecraft:item", "name": item}
            mods = [] if count == 1 else [{"type": "minecraft:set_count", "count": count}]
            if item != rid and ore:
                mods.append({"type": "minecraft:apply_bonus", "enchantment": "minecraft:fortune", "formula": "minecraft:ore_drops"})
            if mods:
                entry["modifier"] = mods
            pool = {"rolls": 1, "entries": [entry], "condition": {"type": "minecraft:survives_explosion"}}
            if item != rid:
                pool["entries"] = [{"type": "minecraft:alternatives", "children": [{"type": "minecraft:item", "name": rid, "condition": "minecraft:tool/can_silk_touch"}, entry]}]
            if self.before("26.3"):
                pool = old_loot(pool)
            self.a.data(f"loot_table/blocks/{n}", {"type": "minecraft:block", "pools": [pool], "random_sequence": f"{self.modid}:blocks/{n}"})
        tab = a.const("tab", "str", "main")
        if ":" not in tab:
            self.tabs.setdefault(tab, None)
        soil = None
        if plant:
            on = a.node_of("on")
            soil = ["#minecraft:supports_vegetation"] if on is None else self.grounds(ctx, on)
        ent, t = None if plant else a.node_of("entity"), cls(RT + "EasyBlock")
        make = "pythonite.rt.EasyPlant::new" if plant else "pythonite.rt.EasyBlock::new"
        if cname:
            make, t = cname[2], cname[3]
        if ent is not None:
            make = self.block_entity(ctx, n, ent, node)
        a.done()
        if not plant:
            self.blocks[rid] = sets.Parent(faces, tool, level, snd == "wood", snd == "metal", not (isinstance(d, ast.Constant) and d.value is None))
        code = f"pythonite.rt.Mods.block({q(n)}, {q(tab)}, p -> {{ {' '.join(p)} }}, {make})"
        if soil is not None:
            code = f"pythonite.rt.EasyPlant.on({code}, {', '.join(map(q, soil))})"
        self.ids[code] = rid
        if ent is not None:
            be = java(T("class", ctx.expr(ent).data))
            code = (f"{PY}.<pythonite.rt.EasyBlock>run(() -> {{ pythonite.rt.EasyBlock b_ = {code}; "
                    f"{be}.TYPE = pythonite.rt.Mods.blockEntity({q(n)}, {be}::new, b_); return b_; }})")
            self.ids[code] = rid
        return E(code, t)

    def m_slab(self, ctx, node, kw):
        return sets.part(self, "slab", ctx, node, kw)

    def m_stairs(self, ctx, node, kw):
        return sets.part(self, "stairs", ctx, node, kw)

    def m_fence(self, ctx, node, kw):
        return sets.part(self, "fence", ctx, node, kw)

    def m_wall(self, ctx, node, kw):
        return sets.part(self, "wall", ctx, node, kw)

    def m_door(self, ctx, node, kw):
        return sets.part(self, "door", ctx, node, kw)

    def m_block_set(self, ctx, node, kw):
        return sets.block_set(self, ctx, node, kw)

    def m_liquid(self, ctx, node, kw):
        return liquids.liquid(self, ctx, node, kw)

    def m_plant(self, ctx, node, kw, cname=None):
        return self.m_block(ctx, node, kw, cname, plant=True)

    def grounds(self, ctx, n) -> list[str]:
        """on=: a block or "#tag", or a list of them."""
        return [self.ref(ctx, x, "`on`") for x in (n.elts if isinstance(n, (ast.List, ast.Tuple)) else [n])]

    # ------------------------------------------------------------------ what grows and stands in the world
    def places(self, ctx, n) -> list:
        """where=: "overworld", "nether", "end", a biome, your dimension, or a list of them."""
        if n is None or isinstance(n, ast.Constant) and n.value is None:
            return None
        out = []
        for x in n.elts if isinstance(n, (ast.List, ast.Tuple)) else [n]:
            if isinstance(x, ast.Constant) and isinstance(x.value, str):
                v = x.value
                if v in ("overworld", "nether", "end"):
                    out.append(v)
                    continue
                if v.startswith("#"):
                    out.append("#" + (v[1:] if ":" in v else "minecraft:" + v[1:]))
                    continue
                full = v if ":" in v else (f"{self.modid}:{v}" if f"{self.modid}:{v}" in self.biomes | self.dimensions else f"minecraft:{v}")
                if full.startswith("minecraft:") and full[10:] not in self.game_files().list("worldgen/biome"):
                    raise CompileError(f"there is no place \"{v}\"", x, suggest(v, [*self.game_files().list("worldgen/biome"), "overworld", "nether", "end"]) or "use overworld, nether, end, a biome or your dimension")
            else:
                full = self.ids.get(ctx.value(x).code)
                if full not in self.biomes | self.dimensions:
                    raise CompileError("`where` takes \"overworld\", \"nether\", \"end\", a biome or a dimension of yours", x)
            if full in self.dimensions:
                home = self.homes.get(full, [])
                if not home or not all(b.startswith(f"{self.modid}:") for b in home):
                    raise CompileError("give that dimension biomes of its own, so that this only appears there", x,
                                       'for example GROVE = mod.biome(like="plains") and mod.dimension(biome=GROVE)')
            out.append(full)
        return out

    def game_files(self):
        if self.game is None:
            from . import worldgen
            self.game = worldgen.Game(self.a.game_jar)
        return self.game

    def write_places(self):
        """The list of biomes for each thing that grows or stands somewhere (a dimension made later can add to it)."""
        for name, (what, places) in self.placed.items():
            values = []
            listed = self.listed.get(name, [])
            for p in [*(places or []), *listed] or ["overworld"]:
                if p in ("overworld", "nether", "end"):
                    values.append(f"#minecraft:is_{p}")
                elif p in self.dimensions:
                    values += self.homes[p]
                    path = f"data/{self.modid}/dimension/{p.split(':')[1]}.json"
                    world = json.loads(self.a.files[path])
                    generator = world["generator"]
                    if generator["type"] == "minecraft:flat":      # a flat world has neither unless asked to
                        settings = generator["settings"]
                        if what == "scatter":
                            settings["features"] = True
                        elif f"{self.modid}:{name}" not in settings["structure_overrides"]:
                            settings["structure_overrides"].append(f"{self.modid}:{name}")
                        self.a.json(path, world)
                else:
                    values += [p, *self.copies.get(p, [])]
            self.a.data(f"tags/worldgen/biome/grows/{name}", {"values": list(dict.fromkeys(values))})

    def height_range(self, ctx, a, places):
        """y= as (low, high), or None for on the ground."""
        y = [self.const(ctx, x, "int", "y") for x in a.const("y", "list", ())]
        if y and (len(y) != 2 or y[0] > y[1]):
            raise CompileError("`y` is two heights, the lower first", a.kw["y"], "for example y=(20, 60)")
        if not y and places == ["nether"]:
            y = [32, 100]      # the ground there is under a roof
        return tuple(y) or None

    def m_scatter(self, ctx, node, kw):
        from . import worldgen
        a = Args(self, ctx, node, kw, ["block"], "mod.scatter")
        rid = self.ref(ctx, self.must(a, "block"), "what to scatter", False)
        n = a.const("id", "str") or rid.split(":")[1] + "_patch"
        self.check_id(n, node)
        self.claim("patch", n, node)
        places = self.places(ctx, a.node_of("where"))
        every, size = a.const("every", "int", 4), a.const("size", "int", 24)
        if not 1 <= every <= 10000 or not 1 <= size <= 256:
            raise CompileError("`every` goes from 1 to 10000 chunks, and `size` from 1 to 256 blocks", node)
        on = a.node_of("on")
        y = self.height_range(ctx, a, places)
        worldgen.scatter(self.a, n, rid, every, size, None if on is None else self.grounds(ctx, on), y, self.before("26.3"), not self.before("26.3"))
        a.done()
        self.placed[n] = ("scatter", places)
        self.write_places()
        code = f"pythonite.rt.Mods.scatter({q(n)})"
        self.ids[code] = f"{self.modid}:{n}"
        self.patches.add(self.ids[code])
        return E(code, cls(MC + "resources/ResourceKey", cls(MC + "world/level/levelgen/placement/PlacedFeature")))

    def m_structure(self, ctx, node, kw):
        from . import worldgen
        a = Args(self, ctx, node, kw, ["id"], "mod.structure")
        n = self.path_name(a, node)
        self.claim("structure", n, node)
        places = self.places(ctx, a.node_of("where"))
        spacing = a.const("spacing", "int", 24)
        if not 2 <= spacing <= 4096:
            raise CompileError("`spacing` goes from 2 to 4096 chunks", a.kw["spacing"])
        y = self.height_range(ctx, a, places)
        loot = a.const("loot", "str")
        if loot is not None and ":" not in loot:
            loot = "minecraft:" + loot
        layers, file = a.node_of("layers"), self.a.root / f"structures/{n}.nbt"
        version = json.loads(self.game_files().jar.read("version.json"))["world_version"]
        if layers is None:
            if not file.is_file():
                raise CompileError(f"what does \"{n}\" look like?", node, f"save it with a structure block and copy the file to structures/{n}.nbt")
            if "key" in a.kw:
                raise CompileError("`key` goes with `layers`", a.kw["key"])
            try:
                data = worldgen.saved_structure(file.read_bytes(), version, loot, self.before("26.3"))
            except (OSError, ValueError, KeyError, IndexError, struct.error):
                raise CompileError(f"structures/{n}.nbt is not a structure file", node, "save it again with a structure block") from None
        else:
            shape = []
            for layer in a.const("layers", "list"):
                if not isinstance(layer, (ast.List, ast.Tuple)):
                    raise CompileError("`layers` is a list of layers, bottom first, each a list of rows of text", layer, 'for example layers=[["###", "###"], ["#.#", "###"]]')
                shape.append([self.const(ctx, row, "str", "layers") for row in layer.elts])
            if not shape or not any(row for rows in shape for row in rows):
                raise CompileError("`layers` is empty", a.kw["layers"])
            width, deep = max(len(r) for rows in shape for r in rows), max(map(len, shape))
            if width > 48 or deep > 48 or len(shape) > 48:
                raise CompileError("a structure is at most 48 blocks each way", a.kw["layers"])
            key = {}
            if (k := a.node_of("key")) is not None:
                for letter, block in zip(*(lambda x: (x.keys, x.values))(self.const(ctx, k, "dict", "key"))):
                    c = self.const(ctx, letter, "str", "key")
                    if len(c) != 1 or c in ". ":
                        raise CompileError("a key is one letter, other than a dot or a space", letter)
                    state = {}
                    if isinstance(block, ast.Constant) and isinstance(block.value, str) and block.value.endswith("]"):
                        name, _, inner = block.value[:-1].partition("[")
                        state = dict(s.split("=", 1) for s in inner.replace(" ", "").split(",") if "=" in s)
                        block = ast.copy_location(ast.Constant(name), block)
                    key[c] = (self.ref(ctx, block, "a block of the structure", False), state)
            for ch in sorted({ch for rows in shape for row in rows for ch in row} - {".", " "} - key.keys()):
                raise CompileError(f"which block is \"{ch}\" in `layers`?", a.kw["layers"], f'add key={{"{ch}": Blocks.STONE_BRICKS}}')
            data = worldgen.structure_file(version, shape, key, loot, self.before("26.3"))
        a.done()
        self.a.files[f"data/{self.modid}/structure/{n}.nbt"] = data
        worldgen.structure(self.a, n, spacing, y)
        self.placed[n] = ("structure", places)
        self.write_places()
        code = f"pythonite.rt.Mods.structure({q(n)})"
        self.ids[code] = f"{self.modid}:{n}"
        self.structures.add(self.ids[code])
        return E(code, cls(MC + "resources/ResourceKey", cls(MC + "world/level/levelgen/structure/Structure")))

    def block_entity(self, ctx, n, ent, node):
        e = ctx.expr(ent)
        u = ctx.user(e.data) if e.kind == "class" else None
        if not u or not self.ix.is_sub(T("class", u.jname), MC + "world/level/block/entity/BlockEntity"):
            raise CompileError("`entity` should be a class of yours that extends BlockEntity", ent, f"class {n.title().replace('_', '')}Entity(BlockEntity): ...")
        if u.ctor:
            raise CompileError(f"{u.name} is already used by another block", ent)
        if u.init:
            raise CompileError("a block entity can't have its own __init__", u.init.node, "give its fields a starting value instead: count: saved[int] = 0")
        me = java(T("class", u.jname))
        u.extra.append(f"public static net.minecraft.world.level.block.entity.BlockEntityType<{me}> TYPE;")
        u.ctor = f"public {u.name}(net.minecraft.core.BlockPos pos, net.minecraft.world.level.block.state.BlockState state) {{ super(TYPE, pos, state); }}"
        if "draw" in u.funcs:
            self.shown(u)
            st, _ = self.step(ctx.mod, u.node)
            st.client = True
            st.lines.append((0, f"pythonite.rt.EasyClient.block_entity_renderer({me}.TYPE, pythonite.rt.PenRenderer.Blocks<{me}>::new);", u.node.lineno))
            self.pen_files()
        tick = "tick" in u.funcs and len(u.funcs["tick"].node.args.args) == 1
        return f"p_ -> new pythonite.rt.EasyEntityBlock(p_, {me}::new, {f'e_ -> (({me}) e_).tick()' if tick else 'null'})"

    def shown(self, u):
        """The players' computers know the saved fields of this block entity."""
        if u.shown:
            return
        u.shown = True
        if "getUpdateTag" not in u.info.methods:
            registries = "HolderLookup" if self.before("26.4") else "HolderGetter"
            u.extra.append(f"@Override public net.minecraft.nbt.CompoundTag getUpdateTag(net.minecraft.core.{registries}.Provider r) {{ return saveCustomOnly(r); }}")
        if "getUpdatePacket" not in u.info.methods:
            u.extra.append("@Override public net.minecraft.network.protocol.Packet<net.minecraft.network.protocol.game.ClientGamePacketListener> getUpdatePacket() { return net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket.create(this); }")
        if "setChanged" not in u.info.methods:
            u.extra.append("@Override public void setChanged() { super.setChanged(); if (level != null && !level.isClientSide()) level.sendBlockUpdated(worldPosition, getBlockState(), getBlockState(), 2); }")

    def before(self, version) -> bool:
        return compare(self.p.minecraft, "<", version)

    def m_ore(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["block"], "mod.ore")
        rid = self.ref(ctx, a.node_of("block"), "the ore", False)
        n = rid.split(":")[1] + "_vein"
        y = [self.const(ctx, x, "int", "y") for x in a.const("y", "list", ())] or [-64, 32]
        where = a.const("where", "str", "overworld")
        if where not in ("overworld", "nether", "end"):
            raise CompileError(f"no place \"{where}\"", a.kw["where"], "use overworld, nether or end")
        targets = {"overworld": ["minecraft:stone_ore_replaceables", "minecraft:deepslate_ore_replaceables"], "nether": ["minecraft:base_stone_nether"], "end": []}[where]
        rules = [{"predicate_type": "minecraft:tag_match", "tag": t} for t in targets] or [{"predicate_type": "minecraft:block_match", "block": "minecraft:end_stone"}]
        old = self.before("26.3")
        ore = {"size": a.const("size", "int", 8), "discard_chance_on_air_exposure": 0.0, "targets": [{"state": {"Name": rid} if old else rid, "target": r} for r in rules]}
        self.a.data(f"worldgen/{'configured_' if old else ''}feature/{n}", {"type": "minecraft:ore", **({"config": ore} if old else ore)})
        self.a.data(f"worldgen/placed_feature/{n}", {"feature": f"{self.modid}:{n}", "placement": [
            {"type": "minecraft:count", "count": a.const("per_chunk", "int", 8)}, {"type": "minecraft:in_square"},
            {"type": "minecraft:height_range", "height": {"type": "minecraft:uniform", "min_inclusive": {"absolute": y[0]}, "max_inclusive": {"absolute": y[1]}}}, {"type": "minecraft:biome"}]})
        a.done()
        return E(f"pythonite.rt.Mods.ore({q(n)}, {q(where)})", VOID)

    def m_portal(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["to"], "mod.portal")
        to = self.must(a, "to")
        target = self.destination(ctx, to)
        n = a.const("id", "str") or target.split(":")[1].removeprefix("the_") + "_portal"
        self.check_id(n, node)
        self.claim("block", n, node)
        frame = self.ref(ctx, self.must(a, "frame"), "`frame`", False)
        light = a.node_of("light")
        light = "minecraft:flint_and_steel" if light is None else self.ref(ctx, light, "`light`", False)
        letters, rows = {"#": frame}, []
        if (key := a.node_of("key")) is not None:
            d = self.const(ctx, key, "dict", "key")
            for k, v in zip(d.keys, d.values):
                c = self.const(ctx, k, "str", "key")
                if len(c) != 1 or c in ". ":
                    raise CompileError("a key is one letter, other than a dot or a space", k)
                letters[c] = self.ref(ctx, v, "a block of the frame", False)
        shape = a.node_of("shape")
        if shape is not None and not (isinstance(shape, ast.Constant) and shape.value is None):
            rows = [self.const(ctx, x, "str", "shape") for x in a.const("shape", "list")]
            width = max(map(len, rows), default=0)
            rows = [r.ljust(width) for r in rows]
            cell = lambda r, c: rows[r][c] if 0 <= r < len(rows) and 0 <= c < width else " "
            if not any("." in r for r in rows):
                raise CompileError("`shape` needs a dot where the portal is", shape, 'for example shape=["####", "#..#", "#..#", "####"]')
            for r, row in enumerate(rows):
                for c, ch in enumerate(row):
                    if ch not in ". " and ch not in letters:
                        raise CompileError(f"which block is \"{ch}\" in `shape`?", shape, f'add key={{"{ch}": Blocks.GLOWSTONE}}, or write # for the frame block')
                    if ch == "." and any(cell(r + i, c + j) == " " for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        raise CompileError("the portal in `shape` must have frame or portal on all four sides", shape, "put # around the dots")
        elif len(letters) > 1:
            raise CompileError("`key` goes with `shape`", a.kw["key"])
        flat = a.const("flat", "bool", False)
        if flat and not rows:
            raise CompileError("a flat portal needs a `shape`", a.kw["flat"], 'for example shape=["###", "#.#", "###"]')
        x = a.node_of("color")
        color = color_for(n) if x is None else self.color(ctx, x, "color")
        self.a.lang[f"block.{self.modid}.{n}"] = a.const("name", "str") or self.title(n)
        a.done()
        self.portal_files(n, color)
        keys = "".join(letters)
        texts = lambda xs: ", ".join(q(x) for x in xs)
        return E(f"pythonite.rt.Portals.add({q(n)}, {q(target)}, {q(light)}, {str(flat).lower()}, new String[]{{{texts(rows)}}}, {q(keys)}, {texts(letters.values())})", VOID)

    def destination(self, ctx, n) -> str:
        """Where a portal leads: RUBY_WORLD, "nether", "end" or "othermod:their_world"."""
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = {"nether": "minecraft:the_nether", "end": "minecraft:the_end", "overworld": ""}.get(n.value, n.value)
            if v == "":
                raise CompileError("a portal already leads back to the overworld", n, "name the other side: your dimension, \"nether\" or \"end\"")
            v = v if ":" in v else f"{self.modid}:{v}"
            if v.startswith(f"{self.modid}:") and v not in self.dimensions:
                raise CompileError(f"there is no dimension \"{n.value}\"", n, "make it with mod.dimension above this line, or write nether or end")
            return v
        rid = self.ids.get(ctx.value(n).code)
        if rid not in self.dimensions:
            raise CompileError("`to` takes a dimension of yours, \"nether\" or \"end\"", n, "for example mod.portal(RUBY_WORLD, frame=RUBY_BLOCK)")
        return rid

    def portal_files(self, n, color):
        tex = f"{self.modid}:block/{n}"
        if self.a.find("block", n) is None:
            self.a.files[f"assets/{self.modid}/textures/block/{n}.png"] = swirl(color)
            self.a.asset_meta(f"textures/block/{n}.png", {"animation": {"frametime": 2}})
        else:
            self.a.texture("block", n, None)
        variants = {}
        for axis, lo, hi, faces in (("x", [0, 0, 6], [16, 16, 10], ("north", "south")), ("z", [6, 0, 0], [10, 16, 16], ("east", "west")), ("y", [0, 6, 0], [16, 10, 16], ("up", "down"))):
            self.a.asset(f"models/block/{n}_{axis}", {"textures": {"particle": tex, "portal": {"force_translucent": True, "sprite": tex}},
                                                        "elements": [{"from": lo, "to": hi, "faces": {f: {"uv": [0, 0, 16, 16], "texture": "#portal"} for f in faces}}]})
            variants[f"axis={axis}"] = {"model": f"{self.modid}:block/{n}_{axis}"}
        self.a.asset(f"blockstates/{n}", {"variants": variants})

    def m_biome(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.biome")
        n = self.path_name(a, node)
        self.claim("biome", n, node)
        like = a.const("like", "str", "plains")
        looks = self.looks(ctx, a, ("sky", "fog", "water", "grass", "leaves"))
        mobs = a.const("mobs", "bool", True)
        shape = self.biome_terrain(ctx, a)
        layers = self.biome_layers(ctx, a)
        ores = self.biome_ores(ctx, a)
        plants = a.const("vegetation", "bool", True)
        patches, games = self.biome_decorations(ctx, a)
        built = [self.made(ctx, x, self.structures, "`structures` takes what you made with mod.structure") for x in self.listed_nodes(a, "structures")]
        a.done()
        worldgen.biome(self.a, self.the_game(), n, like, looks, mobs, node)
        if games or not plants:
            worldgen.biome_decorations(self.a, self.the_game(), n, games, plants)
        for rid in patches + built:
            self.listed.setdefault(rid.split(":")[1], []).append(f"{self.modid}:{n}")
        if ores:
            worldgen.biome_ores(self.a, n, ores, [b for b, _ in layers or []], self.before("26.3"))
        if shape or layers:
            self.lands[f"{self.modid}:{n}"] = (shape, layers)
        code = f"pythonite.rt.Mods.biome({q(n)})"
        self.ids[code] = f"{self.modid}:{n}"
        self.biomes.add(self.ids[code])
        self.write_places()
        return E(code, cls(MC + "resources/ResourceKey", cls(MC + "world/level/biome/Biome")))

    def layout_plan(self, ctx, a) -> str | None:
        """layout=, island_size=, biome_size=, blend= and sea= of a dimension, as Java. None: none of them is given."""
        if not {"layout", "island_size", "biome_size", "blend", "sea"} & a.kw.keys():
            return None
        x = a.node_of("layout")
        island = a.const("island_size", "int")
        layout = "null"
        if not (x is None or isinstance(x, ast.Constant) and x.value is None):
            if self.is_name(ctx, x):
                v = self.const(ctx, x, "str", "layout")
                if v not in ("archipelago", "continents"):
                    raise CompileError(f"no layout \"{v}\"", x, suggest(v, ["archipelago", "continents"]) or "use archipelago or continents, or a function of your own")
                size = island or (220 if v == "archipelago" else 500)
                if not 32 <= size <= 4000:
                    raise CompileError("`island_size` is from 32 to 4000 blocks across", a.kw["island_size"])
                layout = f"pythonite.rt.Terrain.layout({q(v)}, {size})"
            else:
                t = cls(RT + "Place$Layout")
                layout = ctx.coerce(ctx.expr(x, t), t, x, "`layout`")
        if island is not None and not layout.startswith("pythonite.rt.Terrain.layout("):
            raise CompileError("`island_size` goes with a ready-made layout", a.kw["island_size"], 'write layout="archipelago"')
        out = []
        for name, usual, low, high, what in (("biome_size", 200, 32, 4000, "blocks across"), ("blend", 24, 0, 96, "blocks (0: sharp borders)"), ("sea", 63, -64, 300, "(the water's height; -64: no water)")):
            v = a.const(name, "int", usual)
            if not low <= v <= high:
                raise CompileError(f"`{name}` is from {low} to {high} {what}", a.kw[name])
            out.append(v)
        return f"new pythonite.rt.Regions.Plan({out[0]}, {out[1]}, {out[2]}, {layout})"

    def listed_nodes(self, a, name) -> list:
        x = a.node_of(name)
        if x is None or isinstance(x, ast.Constant) and x.value is None:
            return []
        return a.const(name, "list")

    def made(self, ctx, n, known: set, what: str) -> str:
        rid = None if isinstance(n, ast.Constant) else self.ids.get(ctx.value(n).code)
        if rid not in known:
            raise CompileError(what, n)
        return rid

    def biome_decorations(self, ctx, a):
        """decorations=[FLOWERS, "patch_pumpkin"] -> (your patches, the game's placed features)"""
        patches, games = [], []
        for x in self.listed_nodes(a, "decorations"):
            if isinstance(x, ast.Constant) and isinstance(x.value, str):
                v = x.value.removeprefix("minecraft:")
                if not self.game_files().has("worldgen/placed_feature", v):
                    known = self.game_files().list("worldgen/placed_feature")
                    raise CompileError(f"the game has no decoration \"{x.value}\"", x, suggest(v, known) or "for example patch_pumpkin or flower_plains")
                games.append(v)
            else:
                patches.append(self.made(ctx, x, self.patches, "`decorations` takes what you made with mod.scatter, or a name of the game's such as \"patch_pumpkin\""))
        return patches, games

    def is_name(self, ctx, n) -> bool:
        """A text, or a variable that holds one, rather than a function."""
        g = ctx.mod.globals.get(n.id) if isinstance(n, ast.Name) else None
        return isinstance(n, ast.Constant) or bool(g and isinstance(g.node, ast.Assign))

    def shape_function(self, ctx, n) -> str:
        t = cls(RT + "Column$Shape")
        return ctx.coerce(ctx.expr(n, t), t, n, "`terrain`")

    def biome_terrain(self, ctx, a):
        """terrain= of a biome: ("hills", None), (None, Java for your function) or None."""
        x = a.node_of("terrain")
        if x is None or isinstance(x, ast.Constant) and x.value is None:
            return None
        if not self.is_name(ctx, x):
            return None, self.shape_function(ctx, x)
        v = self.const(ctx, x, "str", "terrain")
        if v not in worldgen.LANDS:
            raise CompileError(f"a biome has no terrain \"{v}\"", x, suggest(v, worldgen.LANDS) or "use one of: " + ", ".join(worldgen.LANDS) + ", or a function of your own")
        return v, None

    def biome_layers(self, ctx, a):
        """layers=[("sand", 1), ("sandstone", 4), "stone"]: from the surface down. -> [(block, thickness, 0 = the rest)]"""
        x = a.node_of("layers")
        if x is None or isinstance(x, ast.Constant) and x.value is None:
            return None
        items = a.const("layers", "list")
        out = []
        for i, item in enumerate(items):
            if isinstance(item, ast.Tuple) and len(item.elts) == 2:
                many = self.const(ctx, item.elts[1], "int", "layers")
                if not 1 <= many <= 384:
                    raise CompileError("a layer is from 1 to 384 blocks thick", item)
                out.append((self.ref(ctx, item.elts[0], "a layer", False), many))
            elif i == len(items) - 1:
                out.append((self.ref(ctx, item, "a layer", False), 0))
            else:
                raise CompileError("only the last layer can go without a thickness: it is everything below", item, 'for example layers=[("sand", 3), "sandstone"]')
        if not out:
            raise CompileError("`layers` is empty", x)
        if out[-1][1]:
            out.append(("minecraft:stone", 0))
        return out

    def biome_ores(self, ctx, a):
        """ores=[RUBY_ORE, ("iron_ore", 20), ("gold_ore", 4, (-60, 0))] -> [(block, veins per chunk, low, high)]"""
        x = a.node_of("ores")
        if x is None or isinstance(x, ast.Constant) and x.value is None:
            return []
        out = []
        for item in a.const("ores", "list"):
            parts = item.elts if isinstance(item, ast.Tuple) else [item]
            if not 1 <= len(parts) <= 3:
                raise CompileError("an ore is a block, or (block, veins per chunk), or (block, veins per chunk, (low, high))", item)
            many = self.const(ctx, parts[1], "int", "ores") if len(parts) > 1 else 8
            if not 1 <= many <= 256:
                raise CompileError("there are from 1 to 256 veins per chunk", item)
            low, high = -64, 64
            if len(parts) > 2:
                y = parts[2]
                if not (isinstance(y, ast.Tuple) and len(y.elts) == 2):
                    raise CompileError("the heights are (low, high)", y)
                low, high = (self.const(ctx, e, "int", "ores") for e in y.elts)
                if low > high:
                    raise CompileError("the heights are (low, high), the lower first", y)
            out.append((self.ref(ctx, parts[0], "an ore", False), many, low, high))
        return out

    def looks(self, ctx, a, names) -> dict:
        """The colors given to a dimension or a biome."""
        out = {}
        for k in names:
            x = a.node_of(k)
            if not (x is None or isinstance(x, ast.Constant) and x.value is None):
                out[k] = self.color(ctx, x, k)
        return out

    def biome_name(self, ctx, n) -> str:
        """"desert", or one of yours: RUBY_GROVE."""
        g = ctx.mod.globals.get(n.id) if isinstance(n, ast.Name) else None
        if isinstance(n, ast.Constant) or g and isinstance(g.node, ast.Assign) and isinstance(g.node.value, ast.Constant):
            return self.const(ctx, n, "str", "biome")
        rid = self.ids.get(ctx.value(n).code)
        if rid not in self.biomes:
            raise CompileError("`biome` takes a biome's name, or one you made with mod.biome", n, 'for example biome="desert", or RUBY_GROVE = mod.biome(...) above this line')
        return rid

    def m_dimension(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.dimension")
        n = self.path_name(a, node)
        self.claim("dimension", n, node)
        named = [t for t in worldgen.TERRAINS if t != "own"]
        shape = a.node_of("terrain")
        g = ctx.mod.globals.get(shape.id) if isinstance(shape, ast.Name) else None
        if shape is None or isinstance(shape, ast.Constant) or g and isinstance(g.node, ast.Assign):
            terrain = a.const("terrain", "str", "normal")
            shape = None
            if terrain not in named:
                raise CompileError(f"no terrain \"{terrain}\"", a.kw["terrain"], suggest(terrain, named) or "use one of: " + ", ".join(named) + ", or a function of your own")
        else:                               # def land(column)
            terrain = "own"
            shape = self.shape_function(ctx, shape)
        biomes = None
        if (b := a.node_of("biome")) is not None:
            g = ctx.mod.globals.get(b.id) if isinstance(b, ast.Name) else None
            listed = g.node.value if g and isinstance(g.node, ast.Assign) else b
            if isinstance(listed, (ast.List, ast.Tuple)):
                biomes = [self.biome_name(ctx, x) for x in listed.elts]
            elif not (isinstance(b, ast.Constant) and b.value is None):
                biomes = [self.biome_name(ctx, b)]
            if biomes == []:
                raise CompileError("`biome` is an empty list", b, 'for example biome=["plains", "desert"]')
        plan = self.layout_plan(ctx, a)
        shaped = plan is not None or any(b in self.lands for b in biomes or [])
        if shaped:      # each biome shapes its own land
            if terrain not in ("normal", "own"):
                raise CompileError(f"biomes that shape their own land don't go with terrain=\"{terrain}\"", a.kw["terrain"], "leave the dimension's `terrain` out, or give it a function")
            biomes = biomes or ["plains"]
            plan = plan or "new pythonite.rt.Regions.Plan(200, 24, 63, null)"
            fallback, terrain = shape if terrain == "own" else None, "own"
        layers = None
        if (ls := a.node_of("layers")) is not None:
            if terrain != "flat":
                raise CompileError("`layers` is only for terrain=\"flat\"", ls, "the layers of other land go on its biomes: mod.biome(layers=...)")
            layers = []
            for x in a.const("layers", "list"):
                if not (isinstance(x, ast.Tuple) and len(x.elts) == 2):
                    raise CompileError("a layer is a block and how many of it", x, 'for example layers=[("bedrock", 1), (Blocks.SAND, 5)]')
                layers.append((self.ref(ctx, x.elts[0], "a layer", False), self.const(ctx, x.elts[1], "int", "layers")))
        time = a.const("time", "str")
        if time is not None:
            if terrain in ("nether", "end"):
                raise CompileError(f"there is no sun in a {terrain} world", a.kw["time"], "leave `time` out")
            if time not in worldgen.TIMES:
                raise CompileError(f"no time \"{time}\"", a.kw["time"], "use one of: " + ", ".join(worldgen.TIMES) + "; without `time` the sun moves")
        looks, picture = {}, None
        for k in ("sky", "fog", "clouds"):
            x = a.node_of(k)
            if x is None or isinstance(x, ast.Constant) and x.value is None:
                continue
            if k == "sky" and isinstance(s := self.const(ctx, x, "str", k) if not (isinstance(x, ast.Constant) and isinstance(x.value, int)) else None, str) and not s.startswith("#"):
                picture = self.skybox(s, x)
            elif k == "clouds" and isinstance(x, ast.Constant) and x.value is False:
                looks[k] = None
            else:
                looks[k] = self.color(ctx, x, k)
        light = a.const("light", "float")
        if light is not None and not 0 <= light <= 1:
            raise CompileError("`light` is from 0 (dark) to 1 (bright everywhere)", a.kw["light"])
        scale = a.const("scale", "float")
        if scale is not None and not 0.00001 <= scale <= 30000000:
            raise CompileError("`scale` is how many overworld blocks one block here is worth", a.kw["scale"], "the nether has 8")
        mobs = a.const("mobs", "bool", True)
        a.done()
        made = worldgen.dimension(self.a, self.the_game(), n, terrain, biomes, layers, time and worldgen.TIMES[time], looks, light, scale, mobs, node, shaped)
        extra = "".join(f", {q(x)}" for x in made)
        code = f"pythonite.rt.Mods.dimension({q(n)}, {worldgen.TIMES[time] if time else -1}L{extra})"
        if shaped:
            lands = []
            for b in biomes:
                own, ground = self.lands.get(b, (None, None))
                kind, function = own or ((None, fallback) if fallback else ("plains", None))
                texts = "".join(f", {q(block)}, {q(str(many))}" for block, many in ground or [])
                blocks = f"new String[]{{{texts[2:]}}}" if ground else "(String[]) null"
                full = b if ":" in b else f"minecraft:{b}"
                lands.append(f"new pythonite.rt.Land({q(full)}, {f'(String) {q(kind)}' if kind else function}, {blocks})")
            code = f"pythonite.rt.Terrain.lands({q(n)}, {plan}, {code}, {', '.join(lands)})"
        elif shape:
            code = f"pythonite.rt.Terrain.register({q(n)}, {shape}, {code})"
        if picture:
            code = f"pythonite.rt.Sky.picture({q(picture)}, {code})"
        self.ids[code] = f"{self.modid}:{n}"
        self.dimensions.add(self.ids[code])
        source = json.loads(self.a.files[f"data/{self.modid}/dimension/{n}.json"])["generator"]
        inner = source.get("biome_source") or source.get("settings") or source      # or the list of lands
        home = [inner["biome"]] if "biome" in inner else [x["biome"] for x in inner.get("biomes", []) if isinstance(x, dict)] or \
            [x for x in inner.get("biomes", []) if isinstance(x, str)]
        self.homes[self.ids[code]] = home
        for mine in self.biomes:
            copy = f"{self.modid}:{n}/{mine.split(':')[1]}"
            if copy in home:
                self.copies.setdefault(mine, []).append(copy)
        self.write_places()
        return E(code, cls(MC + "resources/ResourceKey", cls(MC + "world/level/Level")))

    def skybox(self, name, node) -> str:
        """sky="stars": textures/sky/stars.png (or textures/stars.png), a picture all around the player."""
        if ":" in name:
            return name if name.endswith(".png") else name.replace(":", ":textures/", 1) + ".png"
        name = name.removesuffix(".png")
        if self.a.find("sky", name) is None and not (self.a.root / f"resources/assets/{self.modid}/textures/sky/{name}.png").exists():
            raise CompileError(f"there is no textures/sky/{name}.png", node, 'for a picture of your own, save it there; a color is written such as "#ff8800"')
        self.a.texture("sky", name, None)
        self.a.asset_meta(f"textures/sky/{name}.png", {"texture": {"blur": True}})
        return f"{self.modid}:textures/sky/{name}.png"

    def color(self, ctx, n, what) -> int:
        """A color: "#ff8800" or 0xFF8800."""
        v = self.const(ctx, n, "str", what) if isinstance(n, ast.Constant) and isinstance(n.value, str) else self.const(ctx, n, "int", what)
        if isinstance(v, str):
            if not re.fullmatch(r"#?[0-9a-fA-F]{6}", v):
                raise CompileError(f"`{what}` is a color such as \"#ff8800\" or 0xFF8800", n)
            return int(v.lstrip("#"), 16)
        return v

    def the_game(self) -> worldgen.Game:
        """The game's own JSON files."""
        if self.game is None:
            self.game = worldgen.Game(self.a.game_jar)
        return self.game

    def m_advancement(self, ctx, node, kw):
        n = advancements.create(self, ctx, node, kw, Args)
        code = f"pythonite.rt.Advancement.of({q(n)})"
        self.ids[code] = f"{self.modid}:{n}"
        return E(code, cls(advancements.KIND))

    # ------------------------------------------------------------------ recipes and other data

    def recipe(self, a, node, out, body):
        n = a.const("id", "str") or out.split(":")[1]
        k = n
        i = 2
        while ("recipe", k) in self.taken:
            k, i = f"{n}_{i}", i + 1
        self.claim("recipe", k, node)
        a.done()
        self.a.data(f"recipe/{k}", body)
        return E("", VOID, "decl", None)

    def m_shaped(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["result", "pattern", "key"], "mod.shaped")
        out = self.ref(ctx, self.must(a, "result"), "the result", False)
        rows = [self.const(ctx, x, "str", "pattern") for x in a.const("pattern", "list", ())]
        key = a.const("key", "dict")
        if not rows or len(rows) > 3 or any(len(r) > 3 or len(r) != len(rows[0]) for r in rows):
            raise CompileError("the pattern needs 1 to 3 rows of the same length, at most 3 wide", a.kw.get("pattern", node), 'use spaces for empty slots: ["rrr", " s ", " s "]')
        keys = {k.value: self.ref(ctx, v, "an ingredient") for k, v in zip(key.keys, key.values)} if key is not None else {}
        for c in {c for r in rows for c in r if c != " "} - set(keys):
            raise CompileError(f"the pattern uses \"{c}\", but the key does not say what it is", a.kw.get("key", node))
        for c in set(keys) - {c for r in rows for c in r}:
            raise CompileError(f"\"{c}\" is in the key but not in the pattern", a.kw["key"])
        return self.recipe(a, node, out, {"type": "minecraft:crafting_shaped", "category": "misc", "pattern": rows, "key": keys, "result": {"id": out, "count": a.const("count", "int", 1)}})

    def m_shapeless(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["result", "ingredients"], "mod.shapeless")
        out = self.ref(ctx, self.must(a, "result"), "the result", False)
        ing = [self.ref(ctx, x, "an ingredient") for x in a.const("ingredients", "list", ())]
        if not 1 <= len(ing) <= 9:
            raise CompileError("a recipe needs 1 to 9 ingredients", node)
        return self.recipe(a, node, out, {"type": "minecraft:crafting_shapeless", "category": "misc", "ingredients": ing, "result": {"id": out, "count": a.const("count", "int", 1)}})

    def m_smelt(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["ingredient", "result"], "mod.smelt")
        ing, out = self.ref(ctx, self.must(a, "ingredient"), "the ingredient"), self.ref(ctx, self.must(a, "result"), "the result", False)
        secs, xp, blast = a.const("seconds", "float", 10), a.const("xp", "float", 0.1), a.const("blasting", "bool", False)
        body = lambda t, s: {"type": f"minecraft:{t}", "category": "misc", "ingredient": ing, "result": {"id": out}, "experience": xp, "cookingtime": int(s * 20)}
        if blast:
            self.a.data(f"recipe/{out.split(':')[1]}_from_blasting", body("blasting", secs / 2))
        a.kw.setdefault("id", located(ast.Constant(out.split(":")[1] + "_from_smelting"), node))
        return self.recipe(a, node, out, body("smelting", secs))

    def must(self, a, k):
        n = a.node_of(k)
        if n is None:
            raise CompileError(f"{a.what} needs `{k}`", a.node)
        return n

    # ------------------------------------------------------------------ potions

    def m_potion(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["effect"], "mod.potion")
        given = self.must(a, "effect")
        effect = a.code("effect", cls(HOLDER, cls(EFFECT)), None)
        if isinstance(given, ast.Constant) and isinstance(given.value, str):
            word = given.value.removeprefix("minecraft:")
            of = word.split(":")[-1]
        elif own := self.ids.get(effect):
            of = own.split(":")[-1]
        else:
            of = getattr(given, "attr", getattr(given, "id", None))
        of = of and of.lower()
        n = a.const("id", "str") or self.naming.get(id(node)) or self.naming.get(getattr(node, "origin", None)) or of
        if n is None:
            raise CompileError("mod.potion needs an id", node, 'for example mod.potion(effect, id="luck", reagent="emerald")')
        n = self.check_id(n, node)
        for x in (n, "long_" + n, "strong_" + n):
            self.claim("potion", x, node)
        seconds, level = float(a.const("seconds", "float", 180)), a.const("level", "int", 1)
        if not 0 < seconds <= 100_000_000:
            raise CompileError("`seconds` must be more than 0", a.kw["seconds"])
        if not 1 <= level <= 255:
            raise CompileError("`level` must be from 1 to 255", a.kw["level"])
        longer, stronger = a.const("longer", "bool", True), a.const("stronger", "bool", True) and level < 255
        ingredient = self.must(a, "reagent")
        reagent = self.ref(ctx, ingredient, "the reagent", False)
        base, base_code = self.potion_base(ctx, a)
        self.brewable(base, reagent, ingredient)
        own = self.own_effect_title(of) if of else None
        title = a.const("name", "str") or own or self.title(n)
        a.done()
        for form, text in (("potion", "Potion of {}"), ("splash_potion", "Splash Potion of {}"), ("lingering_potion", "Lingering Potion of {}"), ("tipped_arrow", "Arrow of {}")):
            self.a.lang[f"item.minecraft.{form}.effect.{self.modid}.{n}"] = text.format(title)
        me = f"{self.modid}:{n}"
        mixes = [(base, reagent, me)]
        if longer:
            mixes.append((me, "minecraft:redstone", f"{self.modid}:long_{n}"))
        if stronger:
            mixes.append((me, "minecraft:glowstone_dust", f"{self.modid}:strong_{n}"))
        if not self.before("26.3"):
            self.brewing_recipes(mixes)
        flags = f"{str(bool(longer)).lower()}, {str(bool(stronger)).lower()}"
        code = f"pythonite.rt.EasyPotion.create({q(n)}, {effect}, {seconds}, {level}, {flags}).brew({base_code}, {q(reagent)})"
        self.ids[code] = me
        return E(code, cls(RT + "EasyPotion"))

    def own_effect_title(self, n):
        return self.a.lang.get(f"effect.{self.modid}.{n}") or self.title(n)

    def potion_base(self, ctx, a) -> tuple:
        """What `base=` means: its id, and the Java for it."""
        x = a.node_of("base")
        if x is None or isinstance(x, ast.Constant) and isinstance(x.value, str):
            word = "awkward" if x is None else x.value.removeprefix("minecraft:")
            fields = self.ix.get(MC + "world/item/alchemy/Potions").fields
            if word.upper() not in fields:
                raise CompileError(f"there is no potion \"{word}\"", x, suggest(word, [f.lower() for f in fields]))
            return "minecraft:" + word, f"net.minecraft.world.item.alchemy.Potions.{word.upper()}"
        e = ctx.value(x)
        if e.type.name != RT + "EasyPotion" or not self.ids.get(e.code):
            raise CompileError("`base` takes a potion", x, 'for example "awkward", "water" or a potion of your own')
        return self.ids[e.code], e.p() + ".holder()"

    def brewable(self, base, reagent, node):
        """Two potions can't come out of the same bottle and reagent."""
        short = reagent.removeprefix("minecraft:")
        if reagent in ("minecraft:gunpowder", "minecraft:dragon_breath"):
            raise CompileError(f"{short} makes splash and lingering potions, so it can't be a reagent", node)
        start = base.removeprefix("minecraft:")
        taken = base == "minecraft:awkward" and short in AWKWARD_REAGENTS or base == "minecraft:water" and short in (AWKWARD_REAGENTS | WATER_REAGENTS)
        if not self.before("26.3") and reagent.startswith("minecraft:") and base.startswith("minecraft:"):
            taken = taken or self.the_game().has("recipe", f"brewing/potion_{start}_{short}")
        if taken:
            raise CompileError(f"Minecraft already brews something else from {start} and {short}", node, "choose another reagent or base")
        if ("brew", (base, reagent)) in self.taken:
            raise CompileError(f"two potions are brewed from {start} and {short}", node, "choose another reagent or base")
        self.claim("brew", (base, reagent), node)
        if reagent in ("minecraft:redstone", "minecraft:glowstone_dust") and base.startswith(self.modid + ":"):
            raise CompileError(f"{short} already makes the longer or stronger one of that potion", node, "choose another reagent")

    def brewing_recipes(self, mixes):
        """From Minecraft 26.3 every bottle and reagent is a recipe of its own."""
        def bottle(form, potion):
            return {"item": f"minecraft:{form}", "potion_contents": {"potions": potion}}

        def recipe(form, potion, reagent, out_form, out):
            name = "_".join(x.split(":")[-1] for x in (form, potion, reagent))
            self.a.data(f"recipe/brewing/{name}", {
                "type": "minecraft:brewing", "input": bottle(form, potion), "reagent": {"item": reagent},
                "output": {"id": f"minecraft:{out_form}", "components": {"minecraft:potion_contents": {"potion": out}}}})

        for base, reagent, out in mixes:
            for form in ("potion", "splash_potion", "lingering_potion"):
                recipe(form, base, reagent, form, out)
        for _, _, out in mixes:
            recipe("potion", out, "minecraft:gunpowder", "splash_potion", out)
            recipe("splash_potion", out, "minecraft:dragon_breath", "lingering_potion", out)

    # ------------------------------------------------------------------ enchantments

    def m_enchantment(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.enchantment")
        n = self.path_name(a, node)
        self.claim("enchantment", n, node)
        items, slots = self.enchanted_items(ctx, a, n)
        top = a.const("max_level", "int", 1)
        if not 1 <= top <= 255:
            raise CompileError("`max_level` must be from 1 to 255", a.kw["max_level"])
        weight = a.const("weight", "int", 5)
        if not 1 <= weight <= 1024:
            raise CompileError("`weight` must be from 1 (very rare) to 1024", a.kw["weight"])
        curse, treasure = a.const("curse", "bool", False), a.const("treasure", "bool", False)
        every = float(a.const("every", "float", 1))
        where = a.const("slot", "str")
        if where is not None:
            if where not in SLOTS:
                raise CompileError(f"no slot \"{where}\"", a.kw["slot"], "use " + ", ".join(SLOTS))
            slots = [where]
        effects = {}
        if (d := a.const("damage", "float")) is not None:
            effects["minecraft:damage"] = [{"effect": {"type": "minecraft:add", "value": per_level(d)}}]
        if (d := a.const("protection", "float")) is not None:
            # not against /kill and the void; before 26.3 this was written differently
            key, tag = ("condition", "") if self.before("26.3") else ("type", "#")
            normal = {key: "minecraft:damage_source_properties",
                      "predicate": {"tags": [{"expected": False, "id": f"{tag}minecraft:bypasses_invulnerability"}]}}
            effects["minecraft:damage_protection"] = [{"effect": {"type": "minecraft:add", "value": per_level(d)}, "requirements": normal}]
        if (d := a.node_of("attributes")) is not None:
            d = self.const(ctx, d, "dict", "attributes")
            effects["minecraft:attributes"] = [self.bonus(ctx, n, k, v) for k, v in zip(d.keys, d.values)]
        call = lambda event: {"type": f"{self.modid}:pythonite", "enchantment": f"{self.modid}:{n}", "event": event}
        effects["minecraft:post_attack"] = [{"enchanted": "attacker", "affected": "victim", "effect": call("hit")}]
        effects["minecraft:tick"] = [{"effect": call("tick")}]
        excludes = [self.enchantment_id(ctx, x) for x in a.const("excludes", "list", ())]
        title = a.const("name", "str") or self.title(n)
        a.done()
        anvil = 1 if weight >= 10 else 2 if weight >= 5 else 4 if weight >= 2 else 8
        self.a.lang[f"enchantment.{self.modid}.{n}"] = title
        self.a.data(f"enchantment/{n}", {
            "description": {"translate": f"enchantment.{self.modid}.{n}"}, "supported_items": items, "weight": weight, "max_level": top,
            "min_cost": {"base": 5, "per_level_above_first": 10}, "max_cost": {"base": 35, "per_level_above_first": 10},
            "anvil_cost": anvil, "slots": slots, "effects": effects, **({"exclusive_set": excludes} if excludes else {})})
        me = f"{self.modid}:{n}"
        if curse:
            self.a.tag("minecraft:enchantment/curse", me)
        if curse or treasure:
            # treasure is not in the enchanting table: it comes from chests, fishing and librarians
            for t in ("treasure", "tradeable", "on_random_loot"):
                self.a.tag(f"minecraft:enchantment/{t}", me)
        else:
            self.a.tag("minecraft:enchantment/non_treasure", me)
        code = f"pythonite.rt.EasyEnchantment.create({q(n)}, {max(1, round(every * 20))})"
        self.ids[code] = me
        return E(code, cls(RT + "EasyEnchantment"))

    def enchanted_items(self, ctx, a, n):
        """What `on=` means: the items for the JSON file, and the slots where it works."""
        node = a.node_of("on")
        if node is None:
            raise CompileError("mod.enchantment needs `on`, the items it can go on", a.node, 'for example on="sword", on="boots" or on=RUBY_STAFF')
        if isinstance(node, ast.Name) and node.id in ctx.mod.globals and isinstance(s := ctx.mod.globals[node.id].node, ast.Assign) and isinstance(s.value, (ast.List, ast.Constant)):
            node = s.value
        values, slots = [], []
        for x in node.elts if isinstance(node, (ast.List, ast.Tuple)) else [node]:
            word = x.value if isinstance(x, ast.Constant) and isinstance(x.value, str) else None
            if word in ENCHANTABLE:
                tag, slot = ENCHANTABLE[word]
                values.append(tag)
            elif word is not None and not word.startswith("#") and ":" not in word and word not in self.ix.ids["item"] | self.ix.ids["block"]:
                raise CompileError(f"`on` does not know \"{word}\"", x, suggest(word, [*ENCHANTABLE, *self.ix.ids["item"]]) or "use " + ", ".join(ENCHANTABLE) + ", or items")
            else:
                ref = self.ref(ctx, x, "`on`")
                values.append(ref)
                end = ref.rsplit("_", 1)[-1]
                slot = {"helmet": "head", "chestplate": "chest", "leggings": "legs", "boots": "feet"}.get(end, "mainhand")
            if slot not in slots:
                slots.append(slot)
        if not values:
            raise CompileError("`on` is empty", node)
        if len(values) == 1:
            return values[0], slots
        self.a.tag(f"item/enchantable/{n}", *values)    # a list in the file can't mix items and tags; a tag can
        return f"#{self.modid}:enchantable/{n}", slots

    def bonus(self, ctx, n, key, value):
        """One entry of `attributes=`: so much more of an attribute for each level."""
        name = self.const(ctx, key, "str", "attributes")
        known = self.ix.get(ATTR.replace(".", "/")).fields
        path = name.removeprefix("minecraft:")
        if ":" not in path and path.upper() not in known:
            raise CompileError(f"there is no attribute \"{name}\"", key, suggest(path, [x.lower() for x in known]))
        amount = float(self.const(ctx, value, "float", "attributes"))
        full = name if ":" in name else f"minecraft:{name}"
        return {"attribute": full, "id": f"{self.modid}:enchantment.{n}.{full.split(':')[1]}", "amount": per_level(amount), "operation": "add_value"}

    def enchantment_id(self, ctx, x) -> str:
        """SHARPNESS_OF_MINE, Enchantments.SHARPNESS or "sharpness"."""
        if isinstance(x, ast.Constant) and isinstance(x.value, str):
            v = x.value if ":" in x.value else f"minecraft:{x.value}"
            if v.startswith("minecraft:") and not self.the_game().has("enchantment", v[10:]):
                raise CompileError(f"there is no enchantment \"{x.value}\"", x, suggest(v[10:], self.the_game().list("enchantment")))
            return v
        e = ctx.value(x)
        if self.ids.get(e.code):
            return self.ids[e.code]
        if r := re.fullmatch(r"net\.minecraft\.world\.item\.enchantment\.Enchantments\.(\w+)", e.code):
            return "minecraft:" + r[1].lower()
        raise CompileError("`excludes` takes enchantments", x, 'for example ["sharpness"]')

    def m_tag(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id", "values"], "mod.tag")
        kind = a.const("kind", "str", "item")
        n = self.const(ctx, self.must(a, "id"), "str", "id")
        vals = [self.ref(ctx, x, "a tag value") for x in a.const("values", "list", ())]
        a.done()
        ns, _, p = n.rpartition(":")
        self.a.tag(f"{ns or self.modid}:{kind}/{p}", *vals)
        reg = {"item": "ITEM", "block": "BLOCK", "entity_type": "ENTITY_TYPE"}.get(kind)
        if not reg:
            raise CompileError(f"no tag kind \"{kind}\"", a.kw["kind"], "use item, block or entity_type; other tags can be JSON files in resources/data")
        t = {"item": cls(ITEM), "block": cls(BLOCK), "entity_type": cls(ENTITYTYPE, UNKNOWN)}[kind]
        return E(f"pythonite.rt.Mods.tag(net.minecraft.core.registries.Registries.{reg}, {q(n)})", cls(MC + "tags/TagKey", t))

    def m_trade(self, ctx, node, kw):
        trades.trade(self, Args(self, ctx, node, kw, ["villager", "wants", "gives"], "mod.trade"), ctx, node)
        return E("", VOID, "decl", None)

    def m_loot(self, ctx, node, kw):
        """Adds an item to one of the game's loot tables."""
        a = Args(self, ctx, node, kw, ["table", "item"], "mod.loot")
        table = self.const(ctx, self.must(a, "table"), "str", "table")
        item = ctx.coerce(ctx.expr(self.must(a, "item")), cls(MC + "world/level/ItemLike"), node, "`item`")
        chance, count = float(a.const("chance", "float", 1)), a.const("count", "int", 1)
        a.done()
        return E(f"pythonite.rt.Mods.loot({q(table)}, {item}, {chance}, {count})", VOID)

    def m_sound(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.sound")
        n = self.path_name(a, node)
        files = [self.const(ctx, x, "str", "files") for x in a.const("files", "list", ())] or [n]
        for f in files:
            if not (self.a.root / f"sounds/{f}.ogg").exists() and not (self.a.root / f"resources/assets/{self.modid}/sounds/{f}.ogg").exists():
                raise CompileError(f"there is no sounds/{f}.ogg", node, "save the sound as an OGG Vorbis file there (Audacity can export it)")
        self.a.sounds[n] = {"sounds": [f"{self.modid}:{f}" for f in files], **({"subtitle": f"subtitles.{self.modid}.{n}"} if (s := a.const("subtitle", "str")) else {})}
        if s:
            self.a.lang[f"subtitles.{self.modid}.{n}"] = s
        a.done()
        return E(f"pythonite.rt.Mods.sound({q(n)})", cls(MC + "sounds/SoundEvent"))

    def m_tab(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id"], "mod.tab")
        n = self.path_name(a, node)
        ic = a.node_of("icon")
        name = a.const("name", "str") or self.title(n)
        a.done()
        self.a.lang[f"itemGroup.{self.modid}.{n}"] = name
        icon_code = ctx.coerce(ctx.expr(ic), cls(ITEMSTACK), ic, "`icon`") if ic is not None else "net.minecraft.world.item.ItemStack.EMPTY"
        self.tabs[n] = (icon_code, ctx.uses)
        return E(q(n), STRING, const=n)

    CODECS = {"java/lang/Integer": "INT", "java/lang/Double": "DOUBLE", "java/lang/Long": "LONG", "java/lang/Boolean": "BOOL", "java/lang/String": "STRING", "java/lang/Float": "FLOAT"}

    def codec(self, t: T, node) -> str:
        t = box(t)
        if t.name in self.CODECS:
            return f"com.mojang.serialization.Codec.{self.CODECS[t.name]}"
        if t.name == LIST and t.args:
            return f"pythonite.rt.Data.list({self.codec(t.args[0], node)})"
        if t.name == MAP and t.args and t.args[0] == STRING:
            return f"pythonite.rt.Data.dict({self.codec(t.args[1], node)})"
        f = self.ix.find_field(t, "CODEC") if t.kind == "class" else None
        if f and f[0].static and self.ix.is_sub(f[1], "com/mojang/serialization/Codec"):
            return f"{java(erase(t))}.{'OPTIONAL_CODEC' if t.name == ITEMSTACK else 'CODEC'}"
        raise CompileError(f"{show(t)} can't be saved", node, "use int, float, str, bool, BlockPos, ItemStack, or lists and dicts of them")

    def m_data(self, ctx, node, kw):
        a = Args(self, ctx, node, kw, ["id", "default"], "mod.data")
        n = self.path_name(a, node)
        tn, dn = a.node_of("type"), a.node_of("default")
        if tn is not None:
            t = self.p.ann(tn, ctx.mod)
        elif dn is not None:
            t = widen_local(ctx.value(dn).type)
        else:
            raise CompileError("mod.data needs a default value or a type", node, 'for example mod.data("mana", 100) or mod.data("home", type=BlockPos)')
        if t == NULL or any(x.kind == "unknown" for x in t.args):
            raise CompileError("say what is stored", node, "for example mod.data(\"friends\", [], type=list[str])")
        saved, synced, keep = a.const("saved", "bool", True), a.const("synced", "bool", False), a.const("keep_on_death", "bool", True)
        a.done()
        self.claim("data value", n, node)
        if dn is not None:
            d = ctx.coerce(ctx.expr(dn, t), box(t), dn)
        elif optional(tn):
            d = "null"
        elif t.name == RT + "Storage":
            raise CompileError("say how many slots it has", node, f'for example mod.data("{n}", Storage(27))')
        else:
            d = empty(box(t)) or "null"
        return E(f"new pythonite.rt.Data<{java(box(t))}>({q(n)}, () -> {d}, {self.codec(t, node) if saved or synced else 'null'}, {str(saved).lower()}, {str(synced).lower()}, {str(keep).lower()})", cls(RT + "Data", box(t)))

    # ================================================================== decorators on functions

    def compile_function(self, m: Module, s):
        f = getattr(s, "func", None)
        if f is None:
            return          # already reported
        plain = True
        for d in s.decorator_list:
            plain = False
            self.guarded(m, d, lambda: self.decorate(m, f, s, d))
        if f.python or not self.testing and any(self.mod_part(m, d)[0] == "test" for d in s.decorator_list):
            f.python = True     # tests are left out of the jar that players get
            return
        if plain and any(a.annotation is None and a.arg not in {x.arg for x in s.args.args[len(s.args.args) - len(s.args.defaults):]} for a in s.args.args) and not f.hint_params:
            f.later = True     # maybe used as a callback, which gives the types
            return
        self.p.compile_func(f)

    def step(self, m, node, common=None) -> tuple:
        st = Step(m, node, common)
        self.steps.append(st)
        c = Ctx(self.p, m)
        c.uses = st.uses
        return st, c

    def decorate(self, m, f: Func, s, d):
        kind, call = self.mod_part(m, d)
        kw = {k.arg: k.value for k in call.keywords} if call else {}
        node = call or located(ast.Call(d, [], []), d)
        t = d.func if call else d
        if kind and kind.startswith("on."):
            return self.d_event(m, f, s, kind[3:], t)
        if kind == "on":
            return self.d_fabric_event(m, f, s, node)
        if kind:
            fn = getattr(self, "d_" + kind, None)
            if fn is None:
                self.mod_attr(None, kind, t)
                raise CompileError(f"@mod.{kind} can't be used on a function", d, f"@mod.{kind} goes on a class" if kind in ("entity", "config") else None)
            return fn(m, f, s, node, kw)
        root = t.value if isinstance(t, ast.Attribute) else t
        special = m.names.get(getattr(root, "id", ""))
        if special and special.kind == "special" and special.data == "mixin":
            return self.d_mixin(m, f, s, node, kw, t.attr if isinstance(t, ast.Attribute) else "inject")
        if special and special.kind == "special" and special.data == "python":
            self.p.signature(f)
            self.python.append(f)
            return
        if isinstance(t, ast.Attribute):
            st, c = self.step(m, s, "this handler")
            o = c.expr(t.value)
            if o.kind == "class":
                o = c.value(t.value)
            if o.kind == "value" and o.type.name == HOLDER and o.type.args:
                o = E(f"((pythonite.rt.EasyEffect) {o.p()}.value())", cls(RT + "EasyEffect"))
            r = self.ix.find_field(o.type, t.attr) if o.kind == "value" else None
            if r and self.ix.functional(r[1]):
                i = r[1]
                st.lines.append((0, f"{o.p()}.{t.attr} = {self.handler(c, f, i, s, 'net.minecraft.world.InteractionResult.SUCCESS')};", s.lineno))
                return
            opts = [k for x in self.ix.walk(o.type) for k in (self.ix.get(x.name).fields if self.ix.get(x.name) else ()) if k.startswith("on_")] if o.kind == "value" else []
            raise CompileError(f"there is no handler `{t.attr}`", d, suggest(t.attr, opts) or "it has: " + ", ".join(opts))
        raise CompileError("unknown decorator", d)

    def handler(self, c: Ctx, f: Func, iface: T, node, none=None, names=None) -> str:
        """A Java lambda that calls f, giving each parameter by its name."""
        im = self.ix.functional(iface)
        names = list(names or im.names)
        params = f.node.args.args
        need = params[:len(params) - len(f.node.args.defaults)]
        if any(n.startswith("arg") for n in names):       # a Fabric event: by position
            if len(need) > len(names):
                raise CompileError(f"this event gives {len(names)} values", params[-1], "they are: " + ", ".join(show(p) for p in im.params))
            order = list(range(min(len(params), len(names))))
        else:
            order = []
            for a in params:
                if a.arg in names:
                    order.append(names.index(a.arg))
                    continue
                if a in need:
                    hit = []
                    if a.annotation is not None:
                        want = self.p.ann(a.annotation, f.module)
                        hit = [i for i, p in enumerate(im.params) if p.kind == want.kind == "class" and self.ix.is_sub(p, want.name) and names[i] not in {x.arg for x in params}]
                    if len(hit) != 1:
                        raise CompileError(f"`{a.arg}` is not available here", a, suggest(a.arg, names) or f"you can use: {', '.join(f'{n} ({show(p)})' for n, p in zip(names, im.params))}")
                    order.append(hit[0])
                else:
                    order.append(None)
        f.hint_params = [im.params[i] if i is not None else None for i in order]
        ps = self.p.signature(f)
        js = [ident(n) + "_" for n in names]
        args = [c.coerce(E(js[i], im.params[i], simple=True), p[1], a, f"`{p[0]}`") if i is not None else c.default(p[2], p[1]) for i, p, a in zip(order, ps, params)]
        args += [c.default(p[2], p[1]) for p in ps[len(order):]]
        c.uses.append((f.key, node))
        r = self.p.return_type(f)
        code = f"\x03{f.module.name}:{f.jname}\x04({', '.join(args)})"
        return f"({', '.join(js)}) -> {c.adapt(code, r, im.ret, True, node, none if none is not None else 'true' if im.ret == BOOL else None)}"

    def named(self, s, node, kw):
        """Uses the function's name as the id."""
        if not node.args and "id" not in kw:
            kw["id"] = located(ast.Constant(s.name.lower()), node)
        return kw

    def assign_global(self, m, s, e: E, st: Step):
        g = m.globals[s.name]
        self.ensure_global(g)
        code = f"\x03{m.name}:{g.jname}\x04"
        self.ids[code] = self.ids.get(e.code)
        st.uses.append(((m.name, g.jname), s))
        st.lines.append((0, f"{code} = {e.code};", s.lineno))
        return code

    def goal_funcs(self, m, s, d, g):
        """A @mod.goal can be used as Minecraft's goals are: self.goal_selector.add_goal(2, shout(self)).

        For that, functions are written next to it: one makes the Goal for a creature, and one is its when=."""
        args = s.args.args
        if not args or s.args.vararg or s.args.kwarg or s.args.kwonlyargs or s.args.posonlyargs:
            return          # d_goal says what is wrong
        names = [a.arg for a in args]
        needs = names[1:len(names) - len(s.args.defaults)] if len(s.args.defaults) < len(names) else []
        mob = [cls(MC + "world/entity/Mob")] if args[0].annotation is None else None

        def add(suffix, fn):
            name = s.name + suffix
            x = fn.func = Func(name, fn, m, static=True, jname=m.unique(name))
            x.hint_params = mob
            m.funcs[name] = x

        def function(suffix, arguments, body):
            fn = ast.parse(f"def {s.name}{suffix}():\n return 0").body[0]
            fn.args = arguments
            for x in ast.walk(fn.body[0]):
                ast.copy_location(x, d)
            ast.copy_location(fn, d)
            fn.body[0].value = body
            add(suffix, fn)

        def load(x):
            return ast.Name(x, ast.Load())

        def call(what, passed):
            return ast.Call(what, [load(x) for x in passed], [])

        def nothing(body):
            return ast.Lambda(ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]), body)

        def place(tree):
            for x in ast.walk(tree):
                ast.copy_location(x, d)
            return tree

        g.func.hint_params = mob
        m.funcs[s.name + "__do"] = g.func
        check = ast.Constant(True)
        when = next((k.value for k in d.keywords if k.arg == "when"), None) if isinstance(d, ast.Call) else None
        if when is not None and not (isinstance(when, ast.Constant) and when.value is None):
            own = copy.deepcopy(s.args)
            own.defaults = []
            passed = names
            if isinstance(when, ast.Lambda) and len(when.args.args) in (1, len(names)):
                for x, y in zip(own.args, when.args.args):
                    x.arg = y.arg
                test = when.body
            elif isinstance(when, ast.Name):
                other = m.funcs.get(when.id)
                if other is None or len(other.node.args.args) == 1:
                    passed = names[:1]
                test = place(call(load(when.id), [own.args[i].arg for i in range(len(passed))]))
            else:
                raise CompileError("`when` is a lambda or the name of a function", when, f"for example when=lambda {names[0]}: {names[0]}.target is not None")
            yes = place(ast.IfExp(ast.Constant(False), ast.Constant(True), ast.Constant(False)))
            yes.test = test
            function("__when", own, yes)
            check = call(load(s.name + "__when"), names)
        make = "make_ongoing" if isinstance(s, ast.AsyncFunctionDef) else "make_once"
        body = place(ast.Call(ast.Attribute(load(s.name), make, ast.Load()),
                              [load(names[0]), nothing(check), nothing(call(load(s.name + "__do"), names))], []))
        function("__goal", copy.deepcopy(s.args), body)
        code = f"\x03{m.name}:{g.jname}\x04"
        self.goal_factories[code] = m.funcs[s.name + "__goal"]
        self.goal_needs[code] = needs
        if not needs:
            first = copy.deepcopy(s.args)
            first.args, first.defaults = first.args[:1], []
            function("__own", first, place(call(load(s.name + "__goal"), names[:1])))

    def d_goal(self, m, f, s, node, kw):
        """A goal on its own, which any creature can be given."""
        # what goal_funcs wrote is only worth compiling if this goal is all right
        written = {k: m.funcs.pop(k) for k in (s.name + x for x in ("__do", "__when", "__goal", "__own")) if k in m.funcs}
        st, c = self.step(m, s, "a goal")
        a = Args(self, c, node, kw, ["priority"], "mod.goal")
        priority, cooldown, moves = a.const("priority", "int", 2), a.const("cooldown", "float", 0), a.const("moves", "bool", True)
        a.node_of("when")
        everyone = [advancements.creature(self, c, y) for y in a.const("mobs", "list", ())]
        a.done()
        args = s.args.args
        if not args:
            raise CompileError("a goal takes the creature first", s, f"write def {s.name}(mob):")
        t = self.goal_wants(m, s)
        if not self.ix.is_sub(t, MC + "world/entity/Mob"):
            raise CompileError("only creatures have goals", args[0], f"write def {s.name}(mob): or a creature class such as PathfinderMob")
        n = self.check_id(s.name.lower(), s)
        self.claim("goal", n, s)
        g = m.globals[s.name]
        needs = self.goal_needs.get(f"\x03{m.name}:{g.jname}\x04", [])
        if needs and everyone:
            raise CompileError(f"`mobs=` can't know what `{needs[0]}` should be", s, f"give `{needs[0]}` a default value")
        own = "null"
        m.funcs.update(written)
        for suffix in ("__do", "__when", "__goal", "__own"):
            func = m.funcs.get(s.name + suffix)
            if func is None:
                continue
            self.p.signature(func)
            self.p.return_type(func)
            if suffix == "__own":
                c.uses.append((func.key, s))
                own = f"mob_ -> \x03{m.name}:{func.jname}\x04((({java(t)}) mob_))"
        mobs = "".join(f", {q(x)}" for x in everyone)
        e = E(f"new pythonite.rt.Goals.Kind({q(f'{self.modid}:{n}')}, {priority}, {float(cooldown)}, {str(moves and f.is_async).lower()}, {java(t)}.class, {own}{mobs})", cls(RT + "Goals$Kind"))
        self.assign_global(m, s, e, st)

    def goal_wants(self, m, s) -> T:
        """Which creatures a goal is for: what its function's parameter says, or every Mob."""
        note = s.args.args[0].annotation if s.args.args else None
        return self.p.ann(note, m) if note is not None else cls(MC + "world/entity/Mob")

    def shared_goal(self, c: UClass, t: T, x, y) -> str:
        """The Java for a goal of your own in goals=[...]."""
        v = x.value(y)
        if v.type.name != RT + "Goals$Kind":
            raise CompileError("goals= takes ready-made goals and your own @mod.goal functions", y, 'for example goals=["wander", shout]')
        g = x.mod.globals.get(getattr(y, "id", ""))
        named = x.mod.names.get(getattr(y, "id", ""))
        if g is None and named is not None and named.kind == "from":
            g = named.data[0].globals.get(named.data[1])
        if g is not None and hasattr(g, "func"):
            needs = self.goal_needs.get(f"\x03{g.module.name}:{g.jname}\x04")
            if needs:
                raise CompileError(f"`{g.name}` needs `{needs[0]}`", y, f"add it in register_goals: self.goal_selector.add_goal(2, {g.name}(self, ...))")
            want = self.goal_wants(g.module, g.node)
            if not self.ix.is_sub(t, want.name):
                raise CompileError(f"`{g.name}` is for {show(want)}, and {c.name} is not one", y, f"give it to a class that extends {show(want)}")
        return f"pythonite.rt.Goals.give(this, this.goalSelector, {v.code});"

    def d_item(self, m, f, s, node, kw):
        st, c = self.step(m, s, "an item")
        code = self.assign_global(m, s, self.m_item(c, node, self.named(s, node, kw)), st)
        st.lines.append((0, f"{code}.on_use = {self.handler(c, f, cls(RT + 'EasyItem$Use'), s, 'net.minecraft.world.InteractionResult.SUCCESS')};", s.lineno))

    def d_block(self, m, f, s, node, kw):
        st, c = self.step(m, s, "a block")
        kw = self.named(s, node, kw)
        n = self.path_name(Args(self, c, node, kw, ["id"], "mod.block"), node)
        code = self.assign_global(m, s, self.m_block(c, node, kw, (n, s.name, "pythonite.rt.EasyBlock::new", cls(RT + "EasyBlock"))), st)
        st.lines.append((0, f"{code}.on_use = {self.handler(c, f, cls(RT + 'EasyBlock$Use'), s, 'net.minecraft.world.InteractionResult.SUCCESS')};", s.lineno))

    def d_advancement(self, m, f, s, node, kw):
        st, c = self.step(m, s, "an advancement")
        code = self.assign_global(m, s, self.m_advancement(c, node, self.named(s, node, kw)), st)
        st.lines.append((0, f"{code}.on_earned = {self.handler(c, f, cls(advancements.KIND + '$Earned'), s)};", s.lineno))
        advancements.earned_hook(self, m, f, s)

    def d_effect(self, m, f, s, node, kw):
        st, c = self.step(m, s, "an effect")
        a = Args(self, c, node, self.named(s, node, kw), ["id"], "mod.effect")
        n = self.path_name(a, node)
        kind, color, every = a.const("kind", "str", "neutral"), a.const("color", "int", color_for(n)), float(a.const("every", "float", 1))
        if kind.upper() not in ("BENEFICIAL", "HARMFUL", "NEUTRAL"):
            raise CompileError(f"no effect kind \"{kind}\"", a.kw["kind"], "use beneficial, harmful or neutral")
        self.a.lang[f"effect.{self.modid}.{n}"] = a.const("name", "str") or self.title(n)
        self.a.texture("mob_effect", n, lambda: icon(n, color))
        a.done()
        e = E(f"pythonite.rt.Mods.effect({q(n)}, new pythonite.rt.EasyEffect(net.minecraft.world.effect.MobEffectCategory.{kind.upper()}, {color}, {max(1, round(every * 20))}))", cls(HOLDER, cls(EFFECT)))
        code = self.assign_global(m, s, e, st)
        st.lines.append((0, f"((pythonite.rt.EasyEffect) {code}.value()).on_tick = {self.handler(c, f, cls(RT + 'EasyEffect$Tick'), s)};", s.lineno))

    def d_enchantment(self, m, f, s, node, kw):
        st, c = self.step(m, s, "an enchantment")
        code = self.assign_global(m, s, self.m_enchantment(c, node, self.named(s, node, kw)), st)
        st.lines.append((0, f"{code}.on_hit = {self.handler(c, f, cls(RT + 'EasyEnchantment$Hit'), s)};", s.lineno))

    def d_event(self, m, f, s, name, node):
        ms = [x for x in self.ix.get(RT + "Events").methods.items() if x[0] == name]
        if not ms:
            opts = [k for k, v in self.ix.get(RT + "Events").methods.items() if v[0].static and v[0].flags & PUBLIC]
            raise CompileError(f"there is no event `{name}`", node, suggest(name, opts) or "events: " + ", ".join(sorted(opts)))
        st, c = self.step(m, s, "an event")
        st.lines.append((0, f"pythonite.rt.Events.{name}({self.handler(c, f, ms[0][1][0].params[0], s)});", s.lineno))

    def d_fabric_event(self, m, f, s, node):
        st, c = self.step(m, s)
        if len(node.args) != 1:
            raise CompileError("give @mod.on(...) one Fabric event, or use a named one such as @mod.on.player_join", node)
        e = c.value(node.args[0])
        ev = self.ix.as_super(e.type, "net/fabricmc/fabric/api/event/Event")
        if not ev:
            raise CompileError(f"{show(e.type)} is not a Fabric event", node.args[0], "for example @mod.on(ServerTickEvents.END_SERVER_TICK)")
        st.lines.append((0, f"{e.p()}.register({self.handler(c, f, ev.args[0], s)});", s.lineno))

    def d_every(self, m, f, s, node, kw):
        st, c = self.step(m, s)
        a = Args(self, c, node, kw, ["seconds"], "mod.every")
        ticks, secs = a.const("ticks", "int"), a.const("seconds", "float")
        client = a.const("client", "bool", False)
        a.done()
        n = ticks if ticks is not None else round((1 if secs is None else secs) * 20)
        if n < 1:
            raise CompileError("the shortest time is one tick (0.05 seconds)", node)
        if client:
            st.client = True
            st.lines.append((0, f"pythonite.rt.EasyClient.everyTick({n}, {self.handler(c, f, cls(RT + 'EasyClient$Tick'), s)});", s.lineno))
        else:
            st.common = "a server timer"
            st.lines.append((0, f"pythonite.rt.Clock.every({n}, {self.handler(c, f, cls('java/util/function/Consumer', cls(MC + 'server/MinecraftServer')), s, names=['server'])});", s.lineno))

    def d_key(self, m, f, s, node, kw):
        st, c = self.step(m, s)
        st.client = True
        a = Args(self, c, node, kw, ["key"], "mod.key")
        k = self.const(c, self.must(a, "key"), "str", "key").upper()
        name = KEYS.get(k, k)
        if f"KEY_{name}" not in self.ix.get("com/mojang/blaze3d/platform/InputConstants").fields:
            raise CompileError(f"no key \"{k}\"", node, "use a letter, a number, F1 to F12, SPACE, SHIFT, CTRL, ALT, ENTER, TAB, UP, DOWN, LEFT or RIGHT")
        self.a.lang[f"key.{self.modid}.{s.name.lower()}"] = a.const("name", "str") or self.title(s.name.lower())
        self.a.lang.setdefault(f"key.category.{self.modid}.keys", self.a.modname)
        hold = a.const("hold", "bool", False)
        a.done()
        g = m.globals[s.name]
        self.ensure_global(g)
        st.uses.append((("client", "a key"), s))
        st.lines.append((0, f"\x03{m.name}:{g.jname}\x04 = pythonite.rt.EasyClient.key({q(s.name.lower())}, com.mojang.blaze3d.platform.InputConstants.KEY_{name}, {str(hold).lower()}, {self.handler(c, f, cls(RT + 'EasyClient$Key'), s)});", s.lineno))
        g.client = True

    def d_hud(self, m, f, s, node, kw):
        st, c = self.step(m, s)
        st.client = True
        st.lines.append((0, f"pythonite.rt.EasyClient.hud({q(s.name.lower())}, {self.handler(c, f, cls(RT + 'EasyClient$Hud'), s)});", s.lineno))

    # ------------------------------------------------------------------ containers

    def d_container(self, m, f, s, node, kw):
        st, c = self.step(m, s, "a container")
        a = Args(self, c, node, kw, ["title"], "mod.container")
        title = a.const("title", "str") or self.title(s.name.lower())
        a.done()
        n = self.check_id(s.name.lower(), s)
        self.claim("container", n, s)
        self.a.lang[f"container.{self.modid}.{n}"] = title
        hints, give, wants = [], [], "null"
        for i, x in enumerate(f.node.args.args):
            if i == 0:
                hints.append(cls(N.TYPES["Menu"]))
                give.append("m_")
            elif x.arg == "player" and x.annotation is None:
                hints.append(cls(PLAYER))
                give.append("m_.player")
            else:
                t = self.p.ann(x.annotation, f.module) if x.annotation is not None else None
                if t is not None and t.kind == "class" and self.ix.is_sub(t, PLAYER):
                    hints.append(t)
                    give.append(f"(({java(t)}) m_.player)")
                    continue
                if t is None or t.kind != "class" or not self.ix.is_sub(t, MC + "world/level/block/entity/BlockEntity"):
                    raise CompileError(f"a container can't know what `{x.arg}` is", x, "after menu it can take `player` and one block entity, for example def crusher(menu, box: CrusherEntity)")
                if wants != "null":
                    raise CompileError("a container is for one block entity", x)
                hints.append(t)
                give.append(f"(({java(t)}) m_.target)")
                wants = f"{java(t)}.class"
                u = c.user(t.name)
                if u:
                    self.shown(u)       # the player's computer needs the saved fields to draw them
        if not give:
            raise CompileError("a container's function needs `menu`", s, f"def {s.name}(menu):")
        f.hint_params = hints
        self.p.signature(f)
        c.uses.append((f.key, s))
        self.p.return_type(f)
        g = m.globals[s.name]
        self.ensure_global(g)
        code = f"\x03{m.name}:{g.jname}\x04"
        st.uses.append(((m.name, g.jname), s))
        call = f"\x03{f.module.name}:{f.jname}\x04({', '.join(give)})"
        st.lines.append((0, f'{code} = pythonite.rt.EasyContainer.register({q(n)}, net.minecraft.network.chat.Component.translatable({q(f"container.{self.modid}.{n}")}), {wants}, m_ -> {{ {call}; }});', s.lineno))
        screen, _ = self.step(m, s)
        screen.client = True
        screen.lines.append((0, f"pythonite.rt.MenuScreen.register({code});", s.lineno))

    # ------------------------------------------------------------------ commands

    def d_command(self, m, f, s, node, kw):
        st, c = self.step(m, s, "a command")
        a = Args(self, c, node, kw, ["name"], "mod.command")
        name, perm = a.const("name", "str", s.name).lstrip("/"), a.const("permission", "str", "everyone")
        a.done()
        if perm not in ("everyone", "moderator", "op", "admin", "owner"):
            raise CompileError(f"no permission \"{perm}\"", a.kw["permission"], "use everyone, moderator, op, admin or owner")
        params = s.args.args
        hints = [None] * len(params)
        for i, x in enumerate(params):
            if x.arg in ("player", "source") and i == 0:
                hints[i] = cls(SERVERPLAYER if x.arg == "player" else SOURCE)
        f.hint_params = hints
        ps, args, call = self.p.signature(f), [], []
        for i, (pn, t, d) in enumerate(ps):
            if i == 0 and (t.name == SOURCE or pn == "player"):
                call.append("a_.source" if t.name == SOURCE else "a_.source.getPlayerOrException()")
                continue
            ty, get = self.arg_type(t, i == len(ps) - 1, params[i])
            get = get.format(q(pn))
            args.append(f"new pythonite.rt.Cmd.Arg({q(pn)}, r_ -> {ty}, {str(d is not None).lower()})")
            call.append(get if d is None else f"(a_.has({q(pn)}) ? {get} : {c.default(d, t)})")
        c.uses.append((f.key, s))
        code = f"\x03{m.name}:{f.jname}\x04({', '.join(call)})"
        r = self.p.return_type(f)
        if r != VOID and r.name != TASK:
            text = c.coerce(E(code, r), cls(MC + "network/chat/Component"), s, "the answer of a command") if r != STRING else f"pythonite.rt.Conv.text({code})"
            code = f"pythonite.rt.Easy.reply(a_.source, {text})"
        st.lines.append((0, f"pythonite.rt.Cmd.register({', '.join([q(name), q(perm), 'a_ -> { ' + code + '; }', *args])});", s.lineno))

    def arg_type(self, t: T, last, node):
        A, C = "com.mojang.brigadier.arguments.", "net.minecraft.commands.arguments."
        B, T_ = "Bool", "Type"
        if not self.before("26.4"):
            A, B, T_ = C, "Boolean", ""
        r, rc = ("r_", "r_, ") if self.before("26.4") else ("", "")
        el = t.args[0].name if t.name == LIST and t.args else ""
        if t == INT:
            return f"{A}IntegerArgument{T_}.integer()", f"{A}IntegerArgument{T_}.getInteger(a_.ctx, {{0}})"
        if t == LONG:
            return f"{A}LongArgument{T_}.longArg()", f"{A}LongArgument{T_}.getLong(a_.ctx, {{0}})"
        if t == DOUBLE:
            return f"{A}DoubleArgument{T_}.doubleArg()", f"{A}DoubleArgument{T_}.getDouble(a_.ctx, {{0}})"
        if t == BOOL:
            return f"{A}{B}Argument{T_}.bool()", f"{A}{B}Argument{T_}.getBool(a_.ctx, {{0}})"
        if t == STRING:
            return f"{A}StringArgument{T_}.{'greedyString' if last else 'string'}()", f"{A}StringArgument{T_}.getString(a_.ctx, {{0}})"
        if el in (PLAYER, SERVERPLAYER):
            return f"{C}EntityArgument.players()", f"new java.util.ArrayList<{java(t.args[0])}>({C}EntityArgument.getPlayers(a_.ctx, {{0}}))"
        if el == MC + "world/entity/Entity":
            return f"{C}EntityArgument.entities()", f"new java.util.ArrayList<{java(t.args[0])}>({C}EntityArgument.getEntities(a_.ctx, {{0}}))"
        simple_ = {
            PLAYER: ("EntityArgument.player()", "EntityArgument.getPlayer(a_.ctx, {0})"), SERVERPLAYER: ("EntityArgument.player()", "EntityArgument.getPlayer(a_.ctx, {0})"),
            MC + "world/entity/Entity": ("EntityArgument.entity()", "EntityArgument.getEntity(a_.ctx, {0})"),
            BLOCKPOS: ("coordinates.BlockPosArgument.blockPos()", "coordinates.BlockPosArgument.getBlockPos(a_.ctx, {0})"),
            ITEM: (f"item.ItemArgument.item({r})", "item.ItemArgument.getItem(a_.ctx, {0}).item().value()"),
            BLOCK: (f"blocks.BlockStateArgument.block({r})", "blocks.BlockStateArgument.getBlock(a_.ctx, {0}).getState().getBlock()"),
            STATE: (f"blocks.BlockStateArgument.block({r})", "blocks.BlockStateArgument.getBlock(a_.ctx, {0}).getState()"),
            IDENT: ("IdentifierArgument.id()", "IdentifierArgument.getId(a_.ctx, {0})"),
            ENTITYTYPE: (f"ResourceArgument.resource({rc}net.minecraft.core.registries.Registries.ENTITY_TYPE)", "ResourceArgument.getEntityType_(a_.ctx, {0})"),
        }.get(t.name)
        if t.name == ENTITYTYPE:
            return simple_[0].join((C, "")), f"{C}ResourceArgument.getSummonableEntityType(a_.ctx, {{0}}).value()"
        if simple_:
            return C + simple_[0], C + simple_[1]
        raise CompileError(f"a command can't have a parameter of type {show(t)}", node, "use int, float, str, bool, Player, Entity, list[Player], BlockPos, Item, Block or EntityType")

    # ------------------------------------------------------------------ packets

    NET = {"int": "INT", "long": "LONG", "double": "FLOAT", "boolean": "BOOL"}

    def net_type(self, t: T, node):
        if t.kind == "prim" and t.name in self.NET:
            return f"pythonite.rt.Net.{self.NET[t.name]}"
        k = {STRING.name: "STR", BLOCKPOS: "POS", IDENT: "ID", ITEMSTACK: "STACK", "java/lang/Integer": "INT", "java/lang/Double": "FLOAT", "java/lang/Boolean": "BOOL", "java/lang/Long": "LONG"}.get(t.name)
        if k:
            return f"pythonite.rt.Net.{k}"
        if t.name == LIST and t.args:
            return f"pythonite.rt.Net.list({self.net_type(t.args[0], node)})"
        raise CompileError(f"{show(t)} can't be sent over the network", node, "use int, float, str, bool, BlockPos, ItemStack, or a list of them")

    def remote_sig(self, f: Func):
        """Player parameter plus the parameters that travel."""
        a = f.node.args.args
        if not a or a[0].arg != "player":
            raise CompileError(f"the first parameter of a @mod.{f.remote} function must be `player`", f.node, f"def {f.name}(player, ...):")
        if f.params is None:
            f.hint_params = [cls(SERVERPLAYER if f.remote == "server_call" else PLAYER)]
        return self.p.signature(f)

    def d_server_call(self, m, f, s, node, kw):
        ps = self.remote_sig(f)
        f.remote_name = f"{f.jname}_call"
        self.fields[m.name, f.remote_name] = cls(RT + "Net$Channel")
        cs = [self.net_type(t, s.args.args[i + 1]) for i, (_, t, _) in enumerate(ps[1:])]
        client = f.remote == "client_call"
        st, c = self.step(m, s, "a server call" if not client else None)
        st.common = st.common or "a client call"
        args = [f"({java(box(t))}) a_[{i}]" for i, (_, t, _) in enumerate(ps[1:])]
        body = f"\x03{m.name}:{f.jname}\x04({', '.join(['p_', *args])});"
        ch = f"\x03{m.name}:{f.remote_name}\x04"
        if client:
            st.lines.append((0, f"{ch} = pythonite.rt.Net.toClient({', '.join([q(s.name.lower()), *cs])});", s.lineno))
            st2, c2 = self.step(m, s)
            st2.client = True
            c2.uses.append((f.key, s))
            st2.lines.append((0, f"pythonite.rt.EasyClient.receive({ch}, (p_, a_) -> {{ {body} }});", s.lineno))
            f.force_client = True
        else:
            c.uses.append((f.key, s))
            st.lines.append((0, f"{ch} = pythonite.rt.Net.toServer({', '.join([q(s.name.lower()), f'(p_, a_) -> {{ {body} }}', *cs])});", s.lineno))
        self.p.return_type(f)

    d_client_call = d_server_call

    def remote_call(self, ctx, f: Func, n, kw) -> E:
        ps = self.remote_sig(f)
        ch = f"\x03{f.module.name}:{f.jname}_call\x04"
        if f.remote == "server_call":
            args = ctx.match_args(f.name, ps[1:], n, kw)
            ctx.uses.append((("client", f"{f.name}(), which sends a message to the server"), n))
            return E(f"pythonite.rt.EasyClient.send({', '.join([ch, *args])})", VOID)
        args = ctx.match_args(f.name, ps, n, kw)
        return E(f"pythonite.rt.Net.send({', '.join([args[0], ch, *args[1:]])})", VOID)

    def d_test(self, m, f, s, node, kw):
        a = Args(self, Ctx(self.p, m), node, kw, ["seconds"], "mod.test")
        secs = a.const("seconds", "float", 5)
        a.done()
        if not self.testing:
            return
        c = Ctx(self.p, m)
        f.hint_params = [cls(N.TYPES["Test"])]
        self.p.signature(f)
        c.uses.append((f.key, s))
        r = self.p.return_type(f)
        code = f"\x03{m.name}:{f.jname}\x04({'t_' if s.args.args else ''})"
        own = any(isinstance(x, ast.Attribute) and x.attr.startswith("succeed") for x in ast.walk(s))
        body = f"return {code};" if r.name == TASK else f"{code}; return null;"
        self.tests.append((s.name, max(2, round(secs * 20)), f"pythonite.rt.EasyTest.run_test(t_, {str(not own).lower()}, () -> {{ {body} }});", s.lineno, m))

    # ================================================================== classes

    def compile_class(self, m: Module, s):
        c = m.classes[s.name]
        self.p.prepare_class(c)
        for d in s.decorator_list:
            kind, call = self.mod_part(m, d)
            kw = {k.arg: k.value for k in call.keywords} if call else {}
            node = call or located(ast.Call(d, [], []), d)
            if kind in ("item", "block", "entity"):
                getattr(self, "c_" + kind)(m, c, s, node, kw)
            elif kind == "config":
                st, _ = self.step(m, s)
                st.lines.append((0, f"pythonite.rt.ConfigIO.load({java(T('class', c.jname))}.class);", s.lineno))
            elif not (getattr(d, "id", getattr(getattr(d, "func", None), "id", "")) == "dataclass"):
                raise CompileError("this decorator can't be used on a class", d, "on classes you can use @mod.item, @mod.block, @mod.entity, @mod.config and @dataclass")
        if c.goals and not any(self.mod_part(m, d)[0] == "entity" for d in s.decorator_list):
            self.guarded(m, c.goals[0][1], lambda: self.goals_elsewhere(c))
        for f in ([c.init] if c.init else []) + list(c.funcs.values()):
            self.guarded(m, f.node, lambda: self.p.compile_func(f))
        self.check_abstract(c)
        if self.ix.is_sub(T("class", c.jname), N.TYPES["Screen"]):
            self.screen_drawing(c)
        if any(v[3] for v in c.fields.values()):
            self.saved_fields(c, s)

    def screen_drawing(self, c: UClass):
        """draw(self, gui) goes on top of a screen, draw_background(self, gui) behind its buttons."""
        G = N.TYPES["Gui"].replace("/", ".")
        more, give = (", int x_, int y_, float a_", ", x_, y_, a_") if self.before("26.4") else ("", "")
        mine = {u.jname: u for m in self.p.modules.values() for u in m.classes.values()}
        parents, sup = [], c.info.super
        while sup.name in mine:             # your own screens above this one
            parents.append(mine[sup.name])
            sup = parents[-1].info.super
        for name, method in (("draw_background", "extractBackground"), ("draw", "extractRenderState")):
            f = c.funcs.get(name)
            if not f or any(name in u.funcs for u in parents):     # the parent's already calls it, and gets this one
                continue
            if len(f.node.args.args) != 2:
                raise CompileError(f"a screen's {name} needs exactly self and gui", f.node, f"write def {name}(self, gui):   The mouse is at gui.mouse_x and gui.mouse_y")
            if method in c.info.methods:
                raise CompileError(f"use either {name} or {snake(method)}, not both", f.node)
            c.extra.append(f"@Override public void {method}({G} g_{more}) {{ super.{method}(g_{give}); this.{f.jname}(g_); }}")

    def goals_elsewhere(self, c: UClass):
        raise CompileError("only creatures have goals", c.goals[0][1], "put @mod.entity() above the class")

    # ------------------------------------------------------------------ goals

    READY_GOALS = {  # name: (priority, which selector, needs to walk, the Java)
        "swim": (0, "goalSelector", False, "ai.goal.FloatGoal(this)"),
        "flee_players": (1, "goalSelector", True, "ai.goal.AvoidEntityGoal<>(this, net.minecraft.world.entity.player.Player.class, 8.0f, 1.0, 1.3)"),
        "melee": (3, "goalSelector", True, "ai.goal.MeleeAttackGoal(this, 1.2, false)"),
        "wander": (6, "goalSelector", True, "ai.goal.WaterAvoidingRandomStrollGoal(this, 1.0)"),
        "watch_players": (7, "goalSelector", False, "ai.goal.LookAtPlayerGoal(this, net.minecraft.world.entity.player.Player.class, 8.0f)"),
        "look_around": (8, "goalSelector", False, "ai.goal.RandomLookAroundGoal(this)"),
        "fight_back": (1, "targetSelector", True, "ai.goal.target.HurtByTargetGoal(this)"),
        "target_players": (2, "targetSelector", False, "ai.goal.target.NearestAttackableTargetGoal<>(this, net.minecraft.world.entity.player.Player.class, true)"),
    }

    def goals(self, c: UClass, t: T, ready, x, node, damage) -> list[str]:
        """The Java that gives a new creature its goals: the ready ones of goals= and its @mod.goal methods."""
        if not ready and not c.goals:
            return []
        walks = self.ix.is_sub(t, MC + "world/entity/PathfinderMob")
        if not self.ix.is_sub(t, MC + "world/entity/Mob"):
            raise CompileError(f"{c.name} can't have goals", node, "extend Monster, Animal, PathfinderMob or a creature that has them")
        lines = []
        for y in ready:
            v = None if isinstance(y, ast.Constant) else x.value(y)
            if v is not None and not isinstance(v.const, str):
                lines.append(self.shared_goal(c, t, x, y))
                continue
            name = self.const(x, y, "str", "goals")
            if name not in self.READY_GOALS:
                raise CompileError(f'there is no goal "{name}"', y, suggest(name, self.READY_GOALS) or "there are: " + ", ".join(self.READY_GOALS) + ". Others you write with @mod.goal.")
            priority, selector, legs, java_goal = self.READY_GOALS[name]
            if legs and not walks:
                raise CompileError(f'"{name}" is for creatures that walk to places', y, "extend Monster, Animal or PathfinderMob")
            if name == "melee" and damage is None and not self.ix.is_sub(t, MC + "world/entity/monster/Monster"):
                raise CompileError('say how hard it hits for "melee"', y, "add damage=3 to @mod.entity(...)")
            lines.append(f"this.{selector}.addGoal({priority}, new net.minecraft.world.entity.{java_goal});")
        for f, d, check in c.goals:
            call = d if isinstance(d, ast.Call) else located(ast.Call(d, [], []), d)
            a = Args(self, x, call, {k.arg: k.value for k in call.keywords}, ["priority"], "mod.goal")
            priority = a.const("priority", "int", 2)
            cooldown = a.const("cooldown", "float", 0)
            moves = a.const("moves", "bool", True)
            a.node_of("when")
            a.done()
            run = f"() -> this.{f.jname}()" if f.is_async else f"() -> {{ this.{f.jname}(); return null; }}"
            when = f"() -> this.{check.jname}()" if check else "null"
            lines.append(f"pythonite.rt.Goals.add(this, this.goalSelector, {priority}, {float(cooldown)}, {str(moves and f.is_async).lower()}, {when}, {run});")
        return lines

    def check_abstract(self, c: UClass):
        """Methods the parent leaves for you to write."""
        me = T("class", c.jname)
        have = set()
        missing = []
        for x in self.ix.walk(me):
            i = self.ix.get(x.name)
            for ms in i.methods.values() if i else ():
                for m in ms:
                    k = m.name, len(m.params)
                    if not m.flags & ABSTRACT:
                        have.add(k)
                    elif k not in have and x.name != "java/lang/Object" and not m.static:
                        missing.append(m)
        missing = [m for m in missing if (m.name, len(m.params)) not in have]
        if missing and not c.info.interface:
            raise CompileError(f"{c.name} still needs {'these methods' if len(missing) > 1 else 'this method'}", c.node, listing(missing).strip())

    def slot(self, m, c, s, t: T):
        """A static field that holds the registered item, block or entity type of a class."""
        if c.value is not None:         # a function above the class already used it
            return c.value.code
        n = m.unique(c.name + "_")
        self.fields[m.name, n] = t
        c.value = E(f"\x03{m.name}:{n}\x04", t, simple=True)
        return c.value.code

    def ensure_class(self, c: UClass):
        """A function can use an item, block or entity whose class comes later in the file."""
        for d in c.node.decorator_list if c.value is None else ():
            kind, _ = self.mod_part(c.module, d)
            if kind in ("item", "block", "entity"):
                t = T("class", c.jname)
                self.slot(c.module, c, c.node, cls(ENTITYTYPE, t) if kind == "entity" else t)

    def c_item(self, m, c, s, node, kw):
        t = T("class", c.jname)
        if not self.ix.is_sub(t, ITEM):
            raise CompileError(f"{c.name} must extend Item", s, f"class {c.name}(Item):")
        st, x = self.step(m, s, "an item")
        code = self.slot(m, c, s, t)
        n = snake(c.name)
        if not node.args and "id" not in kw:
            kw["id"] = located(ast.Constant(n), node)
        e = self.m_item(x, node, kw, make=java(t) + "::new", t=t)
        self.ids[code] = self.ids[e.code]
        st.lines.append((0, f"{code} = {e.code};", s.lineno))

    def c_block(self, m, c, s, node, kw):
        t = T("class", c.jname)
        if not self.ix.is_sub(t, BLOCK):
            raise CompileError(f"{c.name} must extend Block", s, f"class {c.name}(Block):")
        st, x = self.step(m, s, "a block")
        code = self.slot(m, c, s, t)
        if not node.args and "id" not in kw:
            kw["id"] = located(ast.Constant(snake(c.name)), node)
        n = self.path_name(Args(self, x, node, kw, ["id"], "mod.block"), node)
        e = self.m_block(x, node, kw, (n, c.name, java(t) + "::new", t))
        self.ids[code] = self.ids[e.code]
        st.lines.append((0, f"{code} = {e.code};", s.lineno))

    def c_entity(self, m, c, s, node, kw):
        t = T("class", c.jname)
        shot = self.ix.is_sub(t, RT + "EasyProjectile")
        thing = shot or self.ix.is_sub(t, RT + "EasyEntity")
        if not thing and not self.ix.is_sub(t, MC + "world/entity/LivingEntity"):
            raise CompileError(f"{c.name} must extend a creature class, or Entity", s, f"class {c.name}(Monster): or Zombie, Animal, PathfinderMob... For things that are not alive: class {c.name}(Entity):")
        if c.init:
            raise CompileError("an entity can't have its own __init__", c.init.node, "give fields a starting value in the class, and set things up in register_goals or finalize_spawn")
        me = java(t)
        c.ctor = f"public {c.name}(net.minecraft.world.entity.EntityType<? extends {me}> type, net.minecraft.world.level.Level level) {{ super(type, level); }}"
        st, x = self.step(m, s, "an entity")
        code = self.slot(m, c, s, cls(ENTITYTYPE, t))
        a = Args(self, x, node, kw, ["id"], "mod.entity")
        n = a.const("id", "str") or snake(c.name)
        self.check_id(n, node)
        self.claim("entity", n, node)
        self.entities[c.jname] = f"{self.modid}:{n}"
        monster = self.ix.is_sub(t, MC + "world/entity/monster/Enemy")
        model = a.const("model", "str")
        if model is None and self.a.blockbench(n):
            model = n
        if model is not None and not self.a.blockbench(model):
            raise CompileError(f"there is no models/{model}.bbmodel", a.kw["model"], "save your Blockbench project there with File > Save Project As")
        if thing and c.goals:
            raise CompileError("only creatures have goals", c.goals[0][1], "write def tick(self) instead")
        if "draw" in c.funcs and not thing and model is None:
            raise CompileError("a creature needs a model from Blockbench before it can draw more", c.funcs["draw"].node, f"save one as models/{n}.bbmodel, or extend Entity if it is not alive")
        body = self.a.blockbench(model) if model else None
        cat = a.const("category", "str", "misc" if thing else "monster" if monster else "creature").upper()
        if cat not in self.ix.get(MC + "world/entity/MobCategory").fields:
            raise CompileError(f"no category \"{cat.lower()}\"", a.kw["category"], "use monster, creature, ambient, water_creature or misc")
        size = [float(self.const(x, y, "float", "size")) for y in a.const("size", "list", ())] or (list(body["size"]) if body else [0.4, 0.4] if shot else [1.0, 1.0] if thing else [0.6, 1.8])
        more = "b.fireImmune();" if a.const("fireproof", "bool", False) or thing else ""
        more += "" if a.const("save", "bool", True) else " b.noSave();"
        more += " b.clientTrackingRange(10);" if thing else ""
        st.lines.append((0, f"{code} = pythonite.rt.Mods.<{me}>entity({q(n)}, {me}::new, net.minecraft.world.entity.MobCategory.{cat}, {size[0]}, {size[1]}, b -> {{ {more} }});", s.lineno))
        if model:
            st.lines.append((0, f"pythonite.rt.Anim.register({code}, {', '.join(map(q, body['animations'])) or 'new String[0]'});", s.lineno))
            if "handleEntityEvent" not in c.info.methods:
                c.extra.append("@Override public void handleEntityEvent(byte id) { if (!pythonite.rt.Anim.event(this, id)) super.handleEntityEvent(id); }")
        if shot:
            g, item = a.const("gravity", "float", 0.03), a.node_of("item")
            if "getDefaultGravity" not in c.info.methods:
                c.extra.append(f"@Override protected double getDefaultGravity() {{ return {float(g)}; }}")
            if "draw" not in c.funcs and not model:
                if item is None:
                    raise CompileError(f"how should {c.name} look?", s, 'use item="fire_charge", write def draw(self, pen), or save a model from Blockbench as models/' + n + ".bbmodel")
                look = x.coerce(x.expr(item), cls(ITEMSTACK), item, "`item`")
                c.extra.append(f"@Override public void draw(pythonite.rt.Pen pen) {{ pen.move(0, 0.2, 0).facing().item({look}, 0.6, false); }}")
        if thing:
            self.a.lang[f"entity.{self.modid}.{n}"] = a.const("name", "str") or self.title(n)
            a.done(f"is for creatures, and this class extends {'Projectile' if shot else 'Entity itself'}")
            pen = f"c_ -> new pythonite.rt.PenRenderer(c_, {q(model)}, 0)" if model else "pythonite.rt.PenRenderer::new"
            st2, _ = self.step(m, s)
            st2.client = True
            st2.lines.append((0, f"pythonite.rt.EasyClient.entity_renderer({code}, {pen});", s.lineno))
            self.pen_files()
            return
        base = self.attributes_of(t)
        for k, f in (("health", "MAX_HEALTH"), ("speed", "MOVEMENT_SPEED"), ("damage", "ATTACK_DAMAGE"), ("armor", "ARMOR"), ("follow_range", "FOLLOW_RANGE"), ("knockback_resistance", "KNOCKBACK_RESISTANCE")):
            v = a.const(k, "float")
            if v is not None:
                base += f".add({ATTR}.{f}, {float(v)})"
        st.lines.append((0, f"pythonite.rt.Mods.attributes({code}, {base});", s.lineno))
        name = a.const("name", "str") or self.title(n)
        self.a.lang[f"entity.{self.modid}.{n}"] = name
        tab = a.const("tab", "str", "main")
        if a.const("spawn_egg", "bool", True):
            color = a.const("color", "int", color_for(n))
            egg = n + "_spawn_egg"
            self.claim("item", egg, node)
            if ":" not in tab:
                self.tabs.setdefault(tab, None)
            self.a.lang[f"item.{self.modid}.{egg}"] = f"{name} Spawn Egg"
            self.a.item_model(egg, self.a.texture("item", egg, lambda: icon(egg, color, "egg")))
            st.lines.append((0, f"pythonite.rt.Mods.item({q(egg)}, {q(tab)}, p -> p.{'spawnEgg' if self.before('26.4') else 'spawns'}({code}), net.minecraft.world.item.SpawnEggItem::new);", s.lineno))
        elif color := a.node_of("color"):
            raise CompileError("`color` is the color of the spawn egg, and this creature has spawn_egg=False", color, "remove color=, or spawn_egg=False")
        bar = a.const("boss_bar", "str")
        if bar is not None:
            colors = ("pink", "blue", "red", "green", "yellow", "purple", "white")
            if bar not in colors:
                raise CompileError(f"a boss bar can't be \"{bar}\"", a.kw["boss_bar"], "use " + ", ".join(colors))
            st.lines.append((0, f"pythonite.rt.Boss.register({code}, net.minecraft.world.BossEvent.BossBarColor.{bar.upper()});", s.lineno))
        where = a.const("spawns_in", "str")
        weight, group = a.const("spawn_weight", "int", 20), [self.const(x, y, "int", "group") for y in a.const("group", "list", ())] or [1, 3]
        if where:
            if where not in ("overworld", "nether", "end"):
                raise CompileError(f"no place \"{where}\"", a.kw["spawns_in"], "use overworld, nether or end")
            st.lines.append((0, f"pythonite.rt.Mods.naturalSpawn({code}, net.minecraft.world.entity.MobCategory.{cat}, {weight}, {group[0]}, {group[1]}, {q(where)});", s.lineno))
            if self.ix.is_sub(t, MC + "world/entity/Mob"):
                st.lines.append((0, f"pythonite.rt.Mods.<{me}>spawnRule({code}, {str(monster).lower()});", s.lineno))
        goals = self.goals(c, t, a.const("goals", "list", ()), x, node, a.const("damage", "float"))
        if goals:
            c.ctor = c.ctor.removesuffix(" }") + f" if (!level.isClientSide()) {{ {' '.join(goals)} }} }}"
        tex = a.const("texture", "str", n)
        has = self.a.find("entity", tex)
        a.done()
        st2, _ = self.step(m, s)
        st2.client = True
        if model:
            st2.lines.append((0, f"pythonite.rt.EasyClient.entity_renderer({code}, c_ -> new pythonite.rt.PenRenderer(c_, {q(model)}, {size[0] / 2}));", s.lineno))
            self.pen_files()
            return
        st2.lines.append((0, self.renderer(t, code, self.a.texture("entity", tex, bytes) if has or ":" in tex else None, m, c, tex), s.lineno))

    def pen_files(self):
        self.a.files[f"assets/{self.modid}/textures/pythonite/white.png"] = png([[(255, 255, 255, 255)] * 2] * 2)      # for light without a picture

    def attributes_of(self, t: T):
        for x in self.ix.walk(t):
            i = self.ix.get(x.name)
            for k, ms in i.methods.items() if i and not i.user else ():
                if k.startswith("create") and ms[0].static and ms[0].flags & PUBLIC and not ms[0].params and ms[0].ret.name.endswith("AttributeSupplier$Builder"):
                    return f"{java(T('class', x.name))}.{k}()"
        return "net.minecraft.world.entity.LivingEntity.createLivingAttributes()"

    def renderer(self, t: T, code, texture, m, c, name):
        """Uses the parent mob's own look; anything else looks like a person."""
        R = MC + "client/renderer/entity/"
        ctx = "net.minecraft.client.renderer.entity.EntityRendererProvider.Context"
        for x in self.ix.walk(t):
            n = R + simple(x.name) + "Renderer"
            i = self.ix.get(n)
            if not i or i.flags & ABSTRACT or not any(len(k.params) == 1 and simple(k.params[0].name).endswith("Context") for k in i.methods.get("<init>", [])):
                continue
            if texture is None:
                return f"pythonite.rt.EasyClient.entity_renderer({code}, {java(cls(n))}::new);"
            get = next((g for g in self.ix.find_methods(cls(n), "getTextureLocation") if not g.flags & ABSTRACT), None)
            if get:
                return self.java_renderer(m, c, code, java(cls(n)), java(erase(get.params[0])), texture)
        if texture is None and not (self.a.root / f"resources/assets/{self.modid}/textures/entity/{name}.png").exists():
            self.a.zombies[f"textures/entity/{name}.png"] = c.name
        tex = texture or "minecraft:textures/entity/zombie/zombie.png"
        S, M = "net.minecraft.client.renderer.entity.state.HumanoidRenderState", "net.minecraft.client.model.HumanoidModel"
        base = f"net.minecraft.client.renderer.entity.HumanoidMobRenderer<{java(t)}, {S}, {M}<{S}>>"
        return self.java_renderer(m, c, code, base, S, tex, f"c, new {M}<>(c.bakeLayer(net.minecraft.client.model.geom.ModelLayers.ZOMBIE)), 0.5f", f"@Override public {S} createRenderState() {{ return new {S}(); }}")

    def java_renderer(self, m, c, code, base, state, tex, args="c", extra=""):
        n = c.name + "Renderer"
        if not tex.endswith(".png"):
            ns, p = tex.split(":")
            tex = f"{ns}:textures/{p}.png"
        self.java_files[f"{m.pkg}/{n}"] = (f"package {m.pkg.replace('/', '.')};\n\npublic class {n} extends {base} {{\n"
            f"    private static final net.minecraft.resources.Identifier TEXTURE = net.minecraft.resources.Identifier.parse({q(tex)});\n"
            f"    public {n}(net.minecraft.client.renderer.entity.EntityRendererProvider.Context c) {{ super({args}); }}\n"
            f"    @Override public net.minecraft.resources.Identifier getTextureLocation({state} s) {{ return TEXTURE; }}\n    {extra}\n}}\n")
        return f"pythonite.rt.EasyClient.entity_renderer({code}, {m.pkg.replace('/', '.')}.{n}::new);"

    def saved_fields(self, c: UClass, s):
        t = T("class", c.jname)
        if self.ix.is_sub(t, MC + "world/level/block/entity/BlockEntity"):
            save, load = "saveAdditional", "loadAdditional"
        elif self.ix.is_sub(t, MC + "world/entity/Entity"):
            save, load = "addAdditionalSaveData", "readAdditionalSaveData"
        else:
            raise CompileError("saved[...] fields only work in entities and block entities", s, "for other things use mod.data(...)")
        if save in c.info.methods or load in c.info.methods:
            raise CompileError(f"use either saved[...] fields or your own {save}, not both", s)
        w, r, stores = [], [], []
        for n, (ft, _, static, saved) in c.fields.items():
            if saved and not static:
                j = ident(n)
                if ft.name == RT + "Storage" and save == "saveAdditional":
                    stores.append(j)
                    w.append(f"out.store({q(n)}, pythonite.rt.Storage.CODEC, this.{j});")
                    r.append(f"in.read({q(n)}, pythonite.rt.Storage.CODEC).ifPresent(this.{j}::load);")
                    continue
                k = {"int": "Int", "long": "Long", "double": "Double", "boolean": "Boolean"}.get(ft.name) if ft.kind == "prim" else "String" if ft == STRING else None
                if ft == STRING:
                    w.append(f"if (this.{j} != null) out.putString({q(n)}, this.{j});")
                    r.append(f"this.{j} = in.getStringOr({q(n)}, this.{j});")
                elif k:
                    w.append(f"out.put{k}({q(n)}, this.{j});")
                    r.append(f"this.{j} = in.get{k}Or({q(n)}, this.{j});")
                else:
                    co = self.codec(ft, s)
                    none = q(n + "_is_none")
                    w.append(f"if (this.{j} != null) out.store({q(n)}, {co}, this.{j}); else out.putBoolean({none}, true);")
                    r.append(f"if (in.getBooleanOr({none}, false)) this.{j} = null; else in.read({q(n)}, {co}).ifPresent(v -> this.{j} = v);")
        V = "net.minecraft.world.level.storage."
        c.extra.append(f"@Override public void {save}({V}ValueOutput out) {{ super.{save}(out); {' '.join(w)} }}")
        c.extra.append(f"@Override public void {load}({V}ValueInput in) {{ super.{load}(in); {' '.join(r)} }}")
        if stores and "setLevel" not in c.info.methods:
            c.extra.append(f"@Override public void setLevel(net.minecraft.world.level.Level level) {{ super.setLevel(level); {' '.join(f'this.{j}.own(this);' for j in stores)} }}")
        if stores and "preRemoveSideEffects" not in c.info.methods:
            c.extra.append(f"@Override public void preRemoveSideEffects(net.minecraft.core.BlockPos pos, net.minecraft.world.level.block.state.BlockState state) {{ super.preRemoveSideEffects(pos, state); {' '.join(f'this.{j}.spill(level, pos);' for j in stores)} }}")

    # ================================================================== mixins

    def d_mixin(self, m, f, s, node, kw, kind):
        """@mixin(Class, "method", at="head"): runs a function inside one of the game's own methods."""
        kinds = {"inject": None, "wrap_call": "WrapOperation", "modify_return": "ModifyReturnValue", "wrap_method": "WrapMethod", "modify_value": "ModifyExpressionValue"}
        if kind not in kinds:
            raise CompileError(f"there is no mixin.{kind}", node, "use @mixin, @mixin.wrap_method, @mixin.wrap_call, @mixin.modify_return or @mixin.modify_value")
        c = Ctx(self.p, m)
        a = Args(self, c, node, kw, ["target", "method", "at" if kind == "inject" else "call"], "mixin" + ("" if kind == "inject" else "." + kind))
        tn = self.must(a, "target")
        te = c.expr(tn)
        if te.kind != "class" or self.ix.get(te.data).user:
            raise CompileError("the first argument should be a Minecraft class", tn, "for example @mixin(Creeper, \"tick\")")
        target = te.data
        name = self.const(c, self.must(a, "method"), "str", "method")
        info = self.ix.get(target)
        ms = info.methods.get({"__init__": "<init>"}.get(name, name)) or info.methods.get(camel(name)) or []
        if not ms:
            up = next((x.name for x in self.ix.walk(T("class", target)) if x.name != target and (name in self.ix.get(x.name).methods or camel(name) in self.ix.get(x.name).methods)), None)
            raise CompileError(f"{simple(target)} itself has no method `{name}`", node, f"it comes from {simple(up)}, so use @mixin({simple(up)}, ...)" if up else suggest(name, info.methods))
        params = s.args.args
        if len(ms) > 1:
            ms = [x for x in ms if all(p.annotation is None or p.arg not in x.names or erase(box(self.p.ann(p.annotation, m))).name == erase(box(x.params[x.names.index(p.arg)])).name for p in params)
                  and all(p.arg in (*x.names, "self", "ci", "original", "value", "result", "instance") for p in params)] or ms
        if len(ms) > 1:
            raise CompileError(f"there are {len(ms)} methods called `{name}`", node, "name their parameters, with type hints, to pick one:\n" + listing(ms))
        me = ms[0]
        static = me.static
        bounds = {**dict(info.tparams), **dict(me.tparams)}
        targs = [erase(p, bounds) for p in me.params]
        ret = erase(me.ret, bounds)
        full = f"{me.name}{me.desc}"
        avail = {} if static else {"self": (T("class", target), f"({java(T('class', target))}) (Object) this")}
        avail.update({n: (p, ident(n)) for n, p in zip(me.names, targs)})
        jparams = [f"{java(p)} {ident(n)}" for n, p in zip(me.names, targs)]
        mt = [f"{full}"]
        I, X = "org.spongepowered.asm.mixin.injection.", "com.llamalad7.mixinextras.injector."
        result = VOID
        if kind == "inject":
            at = a.const("at", "str", "head").upper()
            cancel = True
            if at in ("HEAD", "TAIL", "RETURN"):
                atc = f'@{I}At("{at}")'
                cancel = at != "TAIL"
            else:
                atc = f"@{I}At(value = \"INVOKE\", target = {q(self.call_target(c, a.kw['at'], at, node))})"
            if name == "<init>" or me.name == "<init>":
                cancel = False
                if at == "HEAD":
                    raise CompileError("a constructor can't be entered at its head", node, 'use at="tail"')
            ci = cls("org/spongepowered/asm/mixin/injection/callback/" + ("CallbackInfo" if ret == VOID else "CallbackInfoReturnable"), *([] if ret == VOID else [box(ret)]))
            ann = f"@{I}Inject(method = {q(full)}, at = {atc}{', cancellable = true' if cancel else ''})"
            avail["ci"] = (ci, "ci")
            jparams.append(f"{java(ci)} ci")
        elif kind == "modify_return":
            if ret == VOID:
                raise CompileError(f"{name} returns nothing", node, "use @mixin instead")
            ann = f"@{X}ModifyReturnValue(method = {q(full)}, at = @{I}At(\"RETURN\"))"
            avail["result"] = (ret, "result")
            jparams.insert(0, f"{java(ret)} result")
            result = ret
        elif kind == "wrap_method":
            op = cls("com/llamalad7/mixinextras/injector/wrapoperation/Operation", box(ret))
            ann = f"@{X}wrapmethod.WrapMethod(method = {q(full)})"
            avail["original"] = (op, "original")
            f.wraps = dict(zip(me.names, targs)), ret
            jparams.append(f"{java(op)} original")
            result = ret
        else:
            cn = self.must(a, "call")
            tm = self.call_method_of(c, cn, node)
            cb = {**dict(self.ix.get(tm.owner).tparams), **dict(tm.tparams)}
            cr, cps = erase(tm.ret, cb), [erase(p, cb) for p in tm.params]
            tgt = f"L{tm.owner};{tm.name}{tm.desc}"
            at_ = f"@{I}At(value = \"INVOKE\", target = {q(tgt)})"
            if kind == "modify_value":
                ann = f"@{X}ModifyExpressionValue(method = {q(full)}, at = {at_})"
                avail["value"] = (cr, "value")
                jparams.insert(0, f"{java(cr)} value")
            else:
                op = cls("com/llamalad7/mixinextras/injector/wrapoperation/Operation", box(cr))
                ann = f"@{X}wrapoperation.WrapOperation(method = {q(full)}, at = {at_})"
                avail = {} if static else {"self": avail["self"]}
                if not tm.static:
                    avail["instance"] = (T("class", tm.owner), "instance")
                avail.update({n: (p, ident(n)) for n, p in zip(tm.names, cps)})
                avail["original"] = (op, "original")
                f.wraps = {**({} if tm.static else {"instance": T("class", tm.owner)}), **dict(zip(tm.names, cps))}, cr
                jparams = ([] if tm.static else [f"{java(T('class', tm.owner))} instance"]) + [f"{java(p)} {ident(n)}" for n, p in zip(tm.names, cps)] + [f"{java(op)} original"]
            result = cr
        a.done()
        for p in params:
            if p.arg not in avail:
                raise CompileError(f"`{p.arg}` is not available here", p, suggest(p.arg, avail) or "you can use: " + ", ".join(f"{k} ({show(v[0])})" for k, v in avail.items()))
        f.hint_params = [avail[p.arg][0] for p in params]
        ps = self.p.signature(f)
        c.uses.append((f.key, s))
        args = [c.coerce(E(avail[p.arg][1], avail[p.arg][0]), pt[1], p) for p, pt in zip(params, ps)]
        code = f"\x03{m.name}:{f.jname}\x04({', '.join(args)})"
        r = self.p.return_type(f)
        body = f"{code};"
        if result != VOID:
            if r == VOID:
                raise CompileError(f"this function must return {show(result)}", s, "return the new value")
            body = f"return {c.coerce(E(code, r), result, s, 'the result')};"
        elif r != VOID and r.name != TASK and kind == "inject":
            raise CompileError("a @mixin function can't return a value", s, "use ci.cancel(), ci.set_return_value(x), or @mixin.modify_return")
        self.need_public(target)
        top = target.split("$")[0]
        client = target.startswith(N.CLIENT) or any(k[0] == "client" for k, _ in c.uses)
        mc = self.mixin_classes.setdefault(target, {"methods": [], "client": client, "line": s.lineno, "module": m, "uses": c.uses})
        mc["uses"].extend(c.uses) if mc["uses"] is not c.uses else None
        n = f"{self.modid.replace('-', '_')}_{f.jname}_{len(mc['methods'])}"
        mc["methods"].append((f"    {ann}\n    private {'static ' if static else ''}{java(result)} {n}({', '.join(jparams)}) {{\n        {body}\n    }}\n", f, s))
        if client:
            f.force_client = True

    def need_public(self, cname):
        i = self.ix.get(cname)
        while i and not i.flags & PUBLIC:
            self.p.wideners.add(f"accessible class {i.name}")
            i = self.ix.get(i.name.rsplit("$", 1)[0]) if "$" in i.name else None

    def call_method_of(self, c, n, node) -> Method:
        """Entity.hurt written as a value: the method a call goes to."""
        e = c.expr(n)
        if e.kind != "func" or e.data[0] != "static":
            raise CompileError("say which call, as Class.method", n, "for example LivingEntity.heal")
        ms = self.ix.find_methods(T("class", e.data[1]), e.data[2]) or self.ix.find_methods(T("class", e.data[1]), camel(e.data[2]))
        if len(ms) > 1:
            raise CompileError(f"there are {len(ms)} methods called `{e.data[2]}`", n, "pick the exact one in a java/ mixin file (see the guide, Mixins)")
        return ms[0]

    def call_target(self, c, n, at, node):
        raise CompileError(f"no position \"{at.lower()}\"", n, 'use "head", "return" or "tail"; to act on one call inside the method, use @mixin.wrap_call')


def snake(n):
    return re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", n).lower()


def names_in(s):
    if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        yield s.name
    elif isinstance(s, ast.Assign):
        for t in s.targets:
            if isinstance(t, ast.Name):
                yield t.id


def armor_sheet(color):
    from .assets import png, shades
    s = shades(color)
    return png([[s["o" if (x + y) % 7 == 0 else "-" if y % 8 == 7 else "+"] for x in range(64)] for y in range(32)])
