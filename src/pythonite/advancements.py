"""mod.advancement: a mod's own advancements.

An advancement is a JSON file in data/. The parts of it that differ between Minecraft versions (how a creature,
a block or a biome is asked for) are not written from memory: they are copied from the game's own advancements.
"""
from __future__ import annotations

import ast
import json
import re

from . import worldgen
from .errors import CompileError, suggest
from .names import MC, RT

KIND = RT + "Advancement"
FRAMES = ("task", "goal", "challenge")
WAYS = ("get", "eat", "place", "kill", "visit", "enter")
BACKGROUNDS = ("stone", "adventure", "husbandry", "nether", "end")
DIMENSIONS = {"overworld": "minecraft:overworld", "nether": "minecraft:the_nether", "end": "minecraft:the_end"}
# a criterion of the game's own to copy: (advancement, criterion, the id in it that is replaced)
LIKE = {"kill": ("adventure/kill_a_mob", "minecraft:blaze"), "place": ("husbandry/plant_seed", "minecraft:nether_wart"),
        "visit": ("adventure/adventuring_time", "minecraft:beach")}


def like(game, way: str, target: str) -> dict:
    """One of the game's criteria, with our creature, block or biome in it."""
    name, old = LIKE[way]
    criteria = game.read("advancement", name)["criteria"]
    one = criteria.get(old) or criteria[old.split(":")[1]]
    return json.loads(json.dumps(one).replace(json.dumps(old), json.dumps(target)))


def made(decls, ctx, n) -> str | None:
    """The id of an advancement, block, biome... of this mod that is named by a variable."""
    e = ctx.value(n)
    return decls.ids.get(e.code)


def elements(node) -> list:
    if node is None:
        return []
    return list(node.elts) if isinstance(node, (ast.List, ast.Tuple)) else [node]


def creature(decls, ctx, n) -> str:
    """"zombie", "#undead", EntityTypes.ZOMBIE or a class of yours under @mod.entity."""
    known = decls.ix.ids.get("entity", frozenset())
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        v = n.value
        if v.startswith("#"):
            return "#" + (v[1:] if ":" in v else "minecraft:" + v[1:])
        v = v if ":" in v else "minecraft:" + v
        if v.startswith("minecraft:") and known and v[10:] not in known:
            raise CompileError(f"there is no creature \"{v}\"", n, suggest(v[10:], known) or "for one of yours, write its class: kill=Golem")
        return v
    e = ctx.expr(n)
    if e.kind == "class":
        if e.data in decls.entities:
            return decls.entities[e.data]
        raise CompileError("`kill` takes a creature", n, "a class of yours needs @mod.entity, above this line")
    r = re.fullmatch(r"net\.minecraft\.world\.entity\.EntityTypes?\.(\w+)", e.code)
    if r:
        return "minecraft:" + r[1].lower()
    raise CompileError("`kill` takes a creature", n, 'for example kill="zombie", or a class of yours: kill=Golem')


def place_of(decls, ctx, n, way: str) -> str:
    """A biome for `visit`, a dimension for `enter`."""
    mine, what = (decls.biomes, "biome") if way == "visit" else (decls.dimensions, "dimension")
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        v = n.value
        tag = v.startswith("#") and way == "visit"
        v = v.removeprefix("#") if tag else v
        if way == "enter" and v in DIMENSIONS:
            return DIMENSIONS[v]
        full = v if ":" in v else f"minecraft:{v}"
        if tag:
            return "#" + full
        own = f"{decls.modid}:{v}"
        if own in mine:
            return own
        if full.startswith("minecraft:"):
            if way == "visit" and decls.the_game().has("worldgen/biome", v.removeprefix("minecraft:")):
                return full
            if way == "enter":
                raise CompileError(f"there is no dimension \"{n.value}\"", n, "write \"nether\", \"end\", or one of yours made with mod.dimension above this line")
            raise CompileError(f"there is no biome \"{n.value}\"", n, suggest(v, decls.the_game().list("worldgen/biome")))
        return full
    rid = made(decls, ctx, n)
    if rid not in mine:
        raise CompileError(f"`{way}` takes a {what}", n, f"a name, or one you made with mod.{what} above this line")
    return rid


def parent(decls, ctx, n) -> str:
    """`after`: one of yours, or one of the game's such as "story/mine_stone"."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        v = n.value
        own = f"{decls.modid}:{v}"
        if own in decls.advancements:
            return own
        full = v if ":" in v else f"minecraft:{v}"
        if full.startswith("minecraft:") and not decls.the_game().has("advancement", full[10:]):
            names = [*(x.split(":")[1] for x in decls.advancements), *decls.the_game().list("advancement")]
            raise CompileError(f"there is no advancement \"{v}\"", n, suggest(v, names) or "make yours above this line, or name one of the game's, such as \"story/mine_stone\"")
        return full
    rid = made(decls, ctx, n)
    if rid not in decls.advancements:
        raise CompileError("`after` takes an advancement", n, 'one of yours made above this line, or one of the game\'s such as "story/mine_stone"')
    return rid


def background(decls, a) -> str:
    """The picture behind a tab: one of the game's, one of yours in textures/, or a full id."""
    v = a.const("background", "str", "stone")
    if ":" in v:
        return v
    if v in BACKGROUNDS:
        return f"minecraft:gui/advancements/backgrounds/{v}"
    name = v.removesuffix(".png")
    if not (decls.a.find("gui/advancements", name) or (decls.a.root / f"resources/assets/{decls.modid}/textures/gui/advancements/{name}.png").exists()):
        raise CompileError(f"there is no background \"{v}\"", a.kw["background"], "use " + ", ".join(BACKGROUNDS) + f", or save your own as textures/{name}.png")
    return decls.a.texture("gui/advancements", name, None)


def create(decls, ctx, node, kw, args) -> str:
    """Writes the advancement's file and returns its name."""
    a = args(decls, ctx, node, kw, ["id"], "mod.advancement")
    n = decls.path_name(a, node)
    decls.claim("advancement", n, node)
    rid = f"{decls.modid}:{n}"
    criteria, icon = {}, None

    for way in WAYS:
        for x in elements(a.node_of(way)):
            if way in ("get", "eat"):
                what = decls.ref(ctx, x, f"`{way}`")
                one = {"trigger": "minecraft:inventory_changed", "conditions": {"items": [{"items": what}]}} if way == "get" else \
                      {"trigger": "minecraft:consume_item", "conditions": {"item": {"items": what}}}
            elif way == "place":
                what = decls.ref(ctx, x, "`place`", False)
                if what.startswith(f"{decls.modid}:") and ("block", what.split(":", 1)[1]) not in decls.taken or \
                        what.startswith("minecraft:") and what[10:] not in decls.ix.ids["block"]:
                    raise CompileError("`place` takes a block", x, "for something that is not placed, use get=")
                one = like(decls.the_game(), way, what)
            elif way == "kill":
                what = creature(decls, ctx, x)
                one = like(decls.the_game(), way, what)
                mine, _, short = what.partition(":")
                egg = f"{short}_spawn_egg"
                if icon is None and (("item", egg) in decls.taken if mine == decls.modid else mine == "minecraft" and egg in decls.ix.ids["item"]):
                    icon = f"{mine}:{egg}"
                icon = icon or "minecraft:iron_sword"
            else:
                what = place_of(decls, ctx, x, way)
                one = like(decls.the_game(), way, what) if way == "visit" else {"trigger": "minecraft:changed_dimension", "conditions": {"to": what}}
                icon = icon or ("minecraft:filled_map" if way == "visit" else "minecraft:compass")
            if way in ("get", "eat", "place") and icon is None and not what.startswith("#"):
                icon = what
            key, i = f"{way}_{re.sub(r'[^a-z0-9_]+', '_', what.split(':')[-1])}", 2
            while key in criteria:
                key, i = f"{key.rsplit('_', 1)[0] if i > 2 else key}_{i}", i + 1
            criteria[key] = one

    after = a.node_of("after")
    always = a.const("always", "bool", False)
    if always and criteria:
        raise CompileError("with `always` everyone has it, so there is nothing to do for it", a.kw["always"], "take out always, or " + ", ".join(w for w in WAYS if w in kw))
    if not criteria:
        criteria["code"] = {"trigger": "minecraft:tick" if always else "minecraft:impossible"}
    every = not a.const("any", "bool", False)
    requirements = [[k] for k in criteria] if every else [list(criteria)]

    frame = a.const("frame", "str", "task")
    if frame not in FRAMES:
        raise CompileError(f"no frame \"{frame}\"", a.kw["frame"], "use task, goal or challenge")
    picture = a.node_of("icon")
    if picture is not None:
        icon = decls.ref(ctx, picture, "`icon`", False)
    title, about = f"advancements.{decls.modid}.{n}.title", f"advancements.{decls.modid}.{n}.description"
    decls.a.lang[title] = a.const("title", "str") or decls.title(n)
    decls.a.lang[about] = a.const("description", "str", "")
    display = {"icon": {"id": icon or "minecraft:book"}, "title": {"translate": title}, "description": {"translate": about}, "frame": frame,
               "show_toast": a.const("toast", "bool", not always), "announce_to_chat": a.const("announce", "bool", not always),
               "hidden": a.const("hidden", "bool", False)}
    body = {}
    if after is not None:
        if "background" in kw:
            raise CompileError("only an advancement that starts a tab has a background", a.kw["background"], "take out `after` or `background`")
        body["parent"] = parent(decls, ctx, after)
    else:
        display["background"] = background(decls, a)
    body |= {"display": display, "criteria": criteria, "requirements": requirements}
    if xp := a.const("xp", "int"):
        body["rewards"] = {"experience": xp}
    a.done()
    decls.a.data(f"advancement/{n}", body)
    decls.advancements.add(rid)
    return n


def earned_hook(decls, m, f, s):
    """Lets the game tell a mod that a player earned something: one small addition to PlayerAdvancements."""
    target = MC + "server/PlayerAdvancements"
    mc = decls.mixin_classes.setdefault(target, {"methods": [], "client": False, "line": s.lineno, "module": m, "uses": []})
    if any(x[0].startswith("    // earned") for x in mc["methods"]):
        return
    i, mod = "org.spongepowered.asm.mixin.", decls.modid.replace("-", "_")
    player = "net.minecraft.server.level.ServerPlayer"
    mc["methods"].append((f"""    // earned
    @{i}Shadow private {player} player;

    @{i}injection.Inject(method = "award", at = @{i}injection.At(value = "INVOKE", target = "Lnet/minecraft/advancements/AdvancementRewards;grant(L{player.replace('.', '/')};)V"))
    private void {mod}_earned(net.minecraft.advancements.AdvancementHolder holder, String criterion, {i}injection.callback.CallbackInfoReturnable<Boolean> ci) {{
        pythonite.rt.Advancement.earned(holder, this.player);
    }}
""", f, s))
