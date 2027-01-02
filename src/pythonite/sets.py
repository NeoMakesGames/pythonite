"""Slabs, stairs, fences, walls and doors that match a block: mod.slab(RUBY_BLOCK), mod.block_set(RUBY_BLOCK)."""
from __future__ import annotations

import ast
from dataclasses import dataclass

from .assets import color_for, door_icon, door_picture, icon
from .errors import CompileError
from .program import E, q
from .index import cls

RT, PY = "pythonite/rt/", "pythonite.rt.Py"
BLOCK = "net/minecraft/world/level/block/Block"
KINDS = ("slab", "stairs", "fence", "wall", "door")
# the block of the game whose shapes and states each kind copies
LIKE = {"slab": "oak_slab", "stairs": "oak_stairs", "fence": "oak_fence", "wall": "stone_brick_wall", "door": "oak_door"}
# the shape of the crafting recipe, and how many come out of it
CRAFT = {"slab": (["###"], 6), "stairs": (["#  ", "## ", "###"], 4), "fence": (["#/#", "#/#"], 3), "wall": (["###", "###"], 6), "door": (["##", "##", "##"], 3)}
CUT = {"slab": 2, "stairs": 1, "wall": 1}       # in a stonecutter, from one block


@dataclass
class Parent:
    """What is known about a block that parts can be made from."""
    faces: dict | None        # side, top and bottom pictures; None if the block has its own model
    tool: str | None
    level: str | None
    wood: bool
    metal: bool = False
    drops: bool = True


def stem(name: str) -> str:
    """ruby_block -> ruby_slab, marble_bricks -> marble_brick_slab, maple_planks -> maple_slab, as in the game."""
    for end, put in (("_block", ""), ("_planks", ""), ("bricks", "brick"), ("tiles", "tile")):
        if name.endswith(end):
            return name.removesuffix(end) + put
    return name


def game_parent(d, rid: str, node) -> Parent:
    """A block of the game: its pictures and tools are read from the game."""
    game, name = d.game_files(), rid.split(":")[1]
    faces = None
    state = f"assets/minecraft/blockstates/{name}.json"
    variants = game.json(state).get("variants", {}) if state in game.names else {}
    if set(variants) == {""}:      # a block with one state, such as stone or glowstone
        model = variants[""][0] if isinstance(variants[""], list) else variants[""]
        model = game.json(f"assets/minecraft/models/{model['model'].removeprefix('minecraft:')}.json")
        t = model.get("textures", {})
        side = t.get("all", t.get("side"))
        if side is not None:
            faces = {"side": side, "top": t.get("top", t.get("end", side)), "bottom": t.get("bottom", t.get("end", side))}
    tool = next((x for x in ("pickaxe", "axe", "shovel", "hoe") if tagged(game, f"mineable/{x}", rid)), None)
    level = next((x for x in ("diamond", "iron", "stone") if tagged(game, f"needs_{x}_tool", rid)), None)
    return Parent(faces, tool, level, tool == "axe")


def tagged(game, tag: str, rid: str) -> bool:
    if not game.has("tags/block", tag):
        return False
    for v in game.read("tags/block", tag)["values"]:
        v = v["id"] if isinstance(v, dict) else v
        if v == rid or v.startswith("#minecraft:") and tagged(game, v[11:], rid):
            return True
    return False


def parent(d, ctx, a):
    """The block given as `of`: (its id, what is known about it, the Java for it)."""
    n = a.node_of("of")
    if n is None:
        raise CompileError(f"{a.what} needs the block to match", a.node, f"for example {a.what}(RUBY_BLOCK)")
    rid = d.ref(ctx, n, "`of`", False)
    info = d.blocks.get(rid)
    if info is None and rid.startswith("minecraft:") and rid[10:] in d.ix.ids["block"]:
        info = game_parent(d, rid, n)
    if info is None:
        raise CompileError(f"{a.what} needs a full block to match", n, "one made with mod.block (in a file that is read before this line), or a block of the game such as \"stone\"")
    if isinstance(n, ast.Constant):
        java = f"pythonite.rt.Mods.gameBlock({q(rid)})"
    else:
        java = ctx.coerce(ctx.expr(n), cls(BLOCK), n, "`of`")
    return rid, info, java


def faces_of(d, ctx, a, info, node) -> dict:
    """The pictures: texture= if given, else those of the block."""
    tex = a.node_of("texture")
    if tex is None:
        if info.faces is None:
            raise CompileError("the pictures of that block are not known here", node, "say which picture to use, with texture=\"name\" for textures/name.png")
        return info.faces
    pic = lambda name: d.a.texture("block", name, lambda: d.stand_in_cube(name))
    if isinstance(tex, ast.Dict):
        got = {k.value: d.const(ctx, v, "str", "texture") for k, v in zip(tex.keys, tex.values)}
        if "side" not in got or set(got) - {"side", "top", "bottom"}:
            raise CompileError('`texture` needs "side", and can have "top" and "bottom"', tex)
        return {k: pic(got.get(k, got["side"])) for k in ("side", "top", "bottom")}
    return dict.fromkeys(("side", "top", "bottom"), pic(d.const(ctx, tex, "str", "texture")))


def part(d, kind, ctx, node, kw):
    from .decls import Args
    own = ["needs_redstone"] if kind == "door" else []
    a = Args(d, ctx, node, kw, ["of"], f"mod.{kind}")
    rid, info, java = parent(d, ctx, a)
    name = a.const("id", "str")
    name = d.check_id(name, node) if name else f"{stem(rid.split(':')[1])}_{kind}"
    title = a.const("name", "str") or d.title(name)
    faces = faces_of(d, ctx, a, info, node)
    recipe, tab = a.const("recipe", "bool", True), a.const("tab", "str", "main")
    redstone = a.const("needs_redstone", "bool", False) if own else False
    a.done()
    return make(d, kind, node, name, title, rid, info, java, faces, recipe, tab, redstone)


def block_set(d, ctx, node, kw):
    from .decls import Args
    a = Args(d, ctx, node, kw, ["of"], "mod.block_set")
    rid, info, java = parent(d, ctx, a)
    base = a.const("id", "str")
    base = d.check_id(base, node) if base else stem(rid.split(":")[1])
    title = a.const("name", "str") or d.title(base)
    faces = faces_of(d, ctx, a, info, node)
    recipe, tab = a.const("recipe", "bool", True), a.const("tab", "str", "main")
    a.done()
    parts = [make(d, k, node, f"{base}_{k}", f"{title} {k.title()}", rid, info, "b_", faces, recipe, tab, False) for k in KINDS]
    block = cls(BLOCK)
    code = (f"{PY}.<{PY}.T5<{', '.join(['net.minecraft.world.level.block.Block'] * 5)}>>run(() -> {{ var b_ = {java}; "
            f"return new {PY}.T5<>({', '.join(p.code for p in parts)}); }})")
    for i, k in enumerate(KINDS):
        d.ids[f"{code}/{i}"] = f"{d.modid}:{base}_{k}"
    return E(code, cls(RT + "Py$T5", *[block] * 5))


def make(d, kind, node, name, title, of, info, java, faces, recipe, tab, redstone) -> E:
    d.claim("block", name, node)
    d.claim("item", name, node)
    rid = f"{d.modid}:{name}"
    d.a.lang[f"block.{d.modid}.{name}"] = title
    if ":" not in tab:
        d.tabs.setdefault(tab, None)
    if info.tool:
        d.a.tag(f"minecraft:block/mineable/{info.tool}", rid)
    if info.level:
        d.a.tag(f"minecraft:block/needs_{info.level}_tool", rid)
    # what the game treats as a slab, a fence...: walls and fences join up by these
    plural = kind if kind == "stairs" else kind + "s"
    for group in [plural, *([f"wooden_{plural}"] if info.wood and kind != "wall" else [])]:
        d.a.tag(f"minecraft:block/{group}", rid)
        d.a.tag(f"minecraft:item/{group}", rid)
    look(d, kind, name, faces)
    drops(d, kind, name, info)
    if recipe:
        recipes(d, kind, name, of, info, node)
    props = "" if info.drops else "p.noLootTable();"
    if kind == "door":
        opens = "IRON" if redstone else "OAK" if info.wood else "COPPER" if info.metal else "STONE"
        call = f"pythonite.rt.Mods.door({q(name)}, {q(tab)}, {java}, p -> {{ p.noOcclusion(); {props} }}, net.minecraft.world.level.block.state.properties.BlockSetType.{opens})"
    else:
        new = {"slab": "net.minecraft.world.level.block.SlabBlock::new", "fence": "net.minecraft.world.level.block.FenceBlock::new",
               "wall": "net.minecraft.world.level.block.WallBlock::new", "stairs": f"pythonite.rt.Mods.stairs({java})"}[kind]
        call = f"pythonite.rt.Mods.part({q(name)}, {q(tab)}, {java}, p -> {{ {props} }}, {new})"
    d.ids[call] = rid
    return E(call, cls(BLOCK))


def look(d, kind, name, faces):
    """The block states and models are those of a block of the game, with other pictures."""
    game, like = d.game_files(), LIKE[kind]
    if kind == "door":
        faces = door_faces(d, name, faces)
    made = set()

    def model(ref: str) -> str:
        short = ref.removeprefix("minecraft:block/")
        new = name + short[len(like):] if short.startswith(like) else f"{name}_double"
        if new not in made:
            made.add(new)
            if short.startswith(like):
                m = game.json(f"assets/minecraft/models/block/{short}.json")
                m["textures"] = {k: faces.get(k, faces["side"]) for k in m["textures"]}
            else:      # two slabs in one place are the whole block again
                m = {"parent": "minecraft:block/cube_bottom_top", "textures": faces}
            d.a.asset(f"models/block/{new}", m)
        return f"{d.modid}:block/{new}"

    def swap(x):
        if isinstance(x, list):
            return [swap(v) for v in x]
        if isinstance(x, dict):
            return {k: model(v) if k == "model" else swap(v) for k, v in x.items()}
        return x
    d.a.asset(f"blockstates/{name}", swap(game.json(f"assets/minecraft/blockstates/{like}.json")))
    if kind == "door":      # flat in the hand: textures/<id>.png, or drawn from the two halves
        pic = d.a.texture("item", name, lambda: door_icon(picture(d, faces["top"]), picture(d, faces["bottom"]), color_for(name)))
        d.a.item_model(name, pic)
    else:
        held = {"fence": "_inventory", "wall": "_inventory"}.get(kind, "")
        if held:
            model(f"minecraft:block/{like}{held}")
        d.a.item_model(name, None, model=f"{d.modid}:block/{name}{held}")


def picture(d, ref) -> bytes | None:
    """The PNG behind a texture id of this mod or of the game."""
    ref = ref["sprite"] if isinstance(ref, dict) else ref
    ns, _, path = ref.rpartition(":")
    file = f"assets/{ns or 'minecraft'}/textures/{path}.png"
    if file in d.a.files:
        return d.a.files[file]
    game = d.game_files()
    return game.jar.read(file) if file in game.names else None


def door_faces(d, name, faces) -> dict:
    """textures/<id>_top.png and _bottom.png, or the block's picture with a window and a handle."""
    side = faces["side"]
    out = {half: d.a.texture("block", f"{name}_{half}", lambda half=half: door_picture(picture(d, side), half, color_for(name))) for half in ("top", "bottom")}
    if isinstance(side, dict):      # see-through, like the block
        out = {k: {**side, "sprite": v} for k, v in out.items()}
    return {**out, "side": out["bottom"]}


def drops(d, kind, name, info):
    if not info.drops:
        return
    rid, old = f"{d.modid}:{name}", d.before("26.3")

    def state(key, value):
        if old:
            return {"condition": "minecraft:block_state_property", "block": rid, "properties": {key: value}}
        return {"type": "minecraft:match_block", "blocks": rid, "state": {key: value}}
    entry = {"type": "minecraft:item", "name": rid}
    survives = {"type": "minecraft:survives_explosion"}
    if old:
        pool = {"rolls": 1, "entries": [entry], "conditions": [{"condition": survives["type"]}]}
        if kind == "door":
            entry["conditions"] = [state("half", "lower")]
        if kind == "slab":
            entry["functions"] = [{"function": "minecraft:set_count", "count": 2, "conditions": [state("type", "double")]}]
    else:
        pool = {"rolls": 1, "entries": [entry], "condition": survives}
        if kind == "door":
            entry["condition"] = state("half", "lower")
        if kind == "slab":
            entry["modifier"] = [{"type": "minecraft:set_count", "count": 2, "condition": state("type", "double")}]
    d.a.data(f"loot_table/blocks/{name}", {"type": "minecraft:block", "pools": [pool], "random_sequence": f"{d.modid}:blocks/{name}"})


def recipes(d, kind, name, of, info, node):
    rid = f"{d.modid}:{name}"
    pattern, count = CRAFT[kind]
    d.claim("recipe", name, node)
    key = {"#": of, **({"/": "minecraft:stick"} if kind == "fence" else {})}
    d.a.data(f"recipe/{name}", {"type": "minecraft:crafting_shaped", "category": "misc", "pattern": pattern, "key": key, "result": {"id": rid, "count": count}})
    if info.tool == "pickaxe" and kind in CUT:
        d.claim("recipe", f"{name}_from_stonecutting", node)
        d.a.data(f"recipe/{name}_from_stonecutting", {"type": "minecraft:stonecutting", "ingredient": of, "result": {"id": rid, "count": CUT[kind]}})
