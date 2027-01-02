"""mod.liquid(...): acid, molten metal and other liquids of your own."""
from __future__ import annotations

import math

from .assets import color_for, png, shades
from .errors import CompileError
from .index import cls
from .names import RT

# "like": how it behaves unless you say otherwise
LIKE = {"water": {"damage": 0.0, "fire": 0.0, "light": 0, "spread": 7, "flow_time": 0.25, "alpha": 185, "view": 0x90},
        "lava": {"damage": 4.0, "fire": 15.0, "light": 12, "spread": 3, "flow_time": 1.5, "alpha": 255, "view": 0xD0}}

BUCKET = ["................", "................", "....########....", "..##oooooooo##..", "..#oLLLLLLLLo#..", "..#+oLLLLLLo-#..", "..#++oooooo--#..", "...#++++++--#...",
          "...#+++++---#...", "...#+++++---#...", "....#+++---#....", "....#+++---#....", ".....######.....", "................", "................", "................"]


def surface(color: int, alpha: int, size=16, frames=32, flowing=False) -> bytes:
    """A moving picture of the liquid: the frames below each other, each one repeating at its edges."""
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    rows, wave = [], 2 * math.pi / 16
    for f in range(frames):
        t = 2 * math.pi * f / frames
        for y in range(size):
            if flowing:
                y -= f * 32 // frames      # it runs downwards
            row = []
            for x in range(size):
                v = (math.sin(wave * x + math.sin(wave * y + t) * 1.5) + math.sin(wave * (x + y) - t) + math.sin(wave * (2 * y - x) + math.cos(t) * 2)) / 3
                k = 1 + .18 * v + max(0, v - .45) * .7
                row.append((*(min(255, round(c * k)) for c in (r, g, b)), alpha))
            rows.append(row)
    return png(rows)


def bucket(color: int) -> bytes:
    metal = {"#": (70, 72, 78, 255), "o": (222, 224, 230, 255), "+": (170, 173, 182, 255), "-": (125, 128, 138, 255), ".": (0, 0, 0, 0), "L": shades(color)["+"]}
    return png([[metal[c] for c in row] for row in BUCKET])


def liquid(d, ctx, node, kw):
    from .decls import Args
    from .program import E, q

    if d.p.minecraft == "26.1.1":      # "26.1" means its newest patch, which is fine
        raise CompileError("mod.liquid needs Minecraft 26.1.2 or newer", node)
    a = Args(d, ctx, node, kw, ["id"], "mod.liquid")
    n = d.path_name(a, node)
    d.claim("block", n, node)
    d.claim("item", n + "_bucket", node)
    rid = f"{d.modid}:{n}"
    like = a.const("like", "str", "water")
    if like not in LIKE:
        raise CompileError(f"a liquid is like \"water\" or like \"lava\", not \"{like}\"", a.kw["like"])
    base = LIKE[like]
    x = a.node_of("color")
    color = color_for(n) if x is None else d.color(ctx, x, "color")
    damage, fire = float(a.const("damage", "float", base["damage"])), float(a.const("fire", "float", base["fire"]))
    light, spread = a.const("light", "int", base["light"]), a.const("spread", "int", base["spread"])
    flow_time = float(a.const("flow_time", "float", base["flow_time"]))
    for key, value, low, high in (("damage", damage, 0, 1000), ("fire", fire, 0, 10000), ("light", light, 0, 15), ("spread", spread, 1, 7), ("flow_time", flow_time, .05, 60)):
        if not low <= value <= high:
            raise CompileError(f"`{key}` must be from {low:g} to {high:g}", a.kw[key])
    infinite = a.const("infinite", "bool", False)
    cools = a.node_of("cools_into")
    cools = None if cools is None else d.ref(ctx, cools, "`cools_into`", False)
    title = a.const("name", "str") or d.title(n)
    d.a.lang[f"block.{d.modid}.{n}"] = title
    d.a.lang[f"item.{d.modid}.{n}_bucket"] = f"{title} Bucket"
    d.a.lang[f"death.attack.{d.modid}.{n}"] = "%1$s " + a.const("death", "str", f"did not survive the {title}")
    d.a.data(f"damage_type/{n}", {"message_id": f"{d.modid}.{n}", "exhaustion": 0.1, "scaling": "when_caused_by_living_non_player"})

    # pictures: textures/acid.png and textures/acid_flow.png, or made from the colour
    tex = a.const("texture", "str", n)
    own = d.a.find("block", tex) is not None
    speed = 2 if like == "water" else 4

    def picture(name, **shape):
        out = f"textures/block/{name}.png"
        if f"assets/{d.modid}/{out}" not in d.a.files and d.a.find("block", name) is None:
            d.a.asset_meta(out, {"animation": {"frametime": speed}})
        return d.a.texture("block", name, lambda: surface(color, base["alpha"], **shape))
    still = picture(tex)
    flow = still if own and d.a.find("block", tex + "_flow") is None else picture(tex + "_flow", size=32, flowing=True)
    d.a.asset(f"models/block/{n}", {"textures": {"particle": still}})
    d.a.asset(f"blockstates/{n}", {"variants": {"": {"model": f"{d.modid}:block/{n}"}}})
    d.a.item_model(n + "_bucket", d.a.texture("item", n + "_bucket", lambda: bucket(color)))

    # tags: every liquid has one of its own, which is how the game knows to swim in it
    old = d.before("26.4")
    ids = [rid, f"{d.modid}:flowing_{n}"] if old else [rid]
    d.a.tag(f"fluid/{n}", *ids)
    if not old:
        d.a.tag("minecraft:fluid/entity_floatable", *ids)
        if like == "water":
            d.a.tag("minecraft:fluid/swimmable", *ids)
    for t in a.const("tags", "list", ()):
        d.a.tag(d.tag_path("fluid", d.const(ctx, t, "str", "tags")), *ids)
    tab = a.const("tab", "str", "main")
    if ":" not in tab:
        d.tabs.setdefault(tab, None)
    d.stacks[f"{rid}_bucket"] = 1
    a.done()

    st, _ = d.step(ctx.mod, node)
    st.client = True
    names = ", ".join(q(s.split(":", 1)[1]) if s.startswith(d.modid + ":") else q(s) for s in (still, flow))
    st.lines.append((0, f"pythonite.rt.LiquidClient.show({q(n)}, {names}, {hex(base['view'] << 24 | color)});", node.lineno))

    code = (f"pythonite.rt.EasyLiquid.add({q(n)}, {q(tab)}, {str(like == 'lava').lower()}, {spread}, {flow_time}, {damage}, {fire}, "
            f"{light}, {str(infinite).lower()}, {'null' if cools is None else q(cools)})")
    d.ids[code] = rid
    d.liquids.add(rid)
    return E(code, cls(RT + "EasyLiquid"))
