"""mod.trade(): what villagers and the wandering trader buy and sell. The game reads trades from JSON."""
from __future__ import annotations

import ast
import re

from .errors import CompileError, suggest

VILLAGERS = ("armorer", "butcher", "cartographer", "cleric", "farmer", "fisherman", "fletcher", "leatherworker", "librarian",
             "mason", "shepherd", "toolsmith", "weaponsmith")
TRADER = "wandering_trader"
# what the game's own trades give a villager, level by level, when it sells something and when it buys something
SELLING, BUYING = (1, 5, 10, 15, 30), (2, 10, 20, 30, 30)
# the game's items that don't stack to 64. An offer with more in one slot would show up empty in the game.
ONE = re.compile(r".*_(sword|shovel|pickaxe|axe|hoe|spear|helmet|chestplate|leggings|boots|boat|raft|harness|bed|shulker_box|bundle|horse_armor|nautilus_armor|banner_pattern|stew|soup|potion|bucket)"
                 r"|.*minecart|music_disc_.*|potion|saddle|carrot_on_a_stick|warped_fungus_on_a_stick|elytra|wolf_armor|flint_and_steel|bow|crossbow|shulker_box|bundle"
                 r"|fishing_rod|spyglass|cake|shears|writable_book|mace|enchanted_book|shield|totem_of_undying|knowledge_book|debug_stick|trident|goat_horn|brush")
SIXTEEN = re.compile(r".*_(sign|cushion|banner)|bucket|snowball|ice_ball|egg|blue_egg|brown_egg|ender_pearl|written_book|armor_stand|honey_bottle|straw_bed")


def stacks_to(item: str) -> int:
    """How many of one of the game's items fit in a slot."""
    n = item.removeprefix("minecraft:")
    return 16 if SIXTEEN.fullmatch(n) else 1 if ONE.fullmatch(n) else 64


def stack(d, ctx, n, what) -> dict:
    """RUBY or (RUBY, 5)."""
    count = 1
    if isinstance(n, ast.Tuple):
        if len(n.elts) != 2:
            raise CompileError(f"{what} is an item, or an item and how many", n, "for example (Items.EMERALD, 5)")
        n, c = n.elts
        count = d.const(ctx, c, "int", what)
        if not 1 <= count <= 64:
            raise CompileError(f"{what}: how many must be from 1 to 64", c)
    item = d.ref(ctx, n, what, False)
    most = d.stacks.get(item, 64) if item.startswith(d.modid + ":") else stacks_to(item)
    if item == "minecraft:air":
        raise CompileError(f"{what} can't be air", n)
    if count > most:
        raise CompileError(f"{what}: only {most} of {item.split(':')[1]} fit in one slot, not {count}", n,
                           "sell them one at a time" if most == 1 else f"use {most} or fewer")
    return {"id": item} if count == 1 else {"id": item, "count": count}


def trade(d, a, ctx, node):
    """d is the Decls, a the arguments of the call."""
    who = d.const(ctx, d.must(a, "villager"), "str", "villager").removeprefix("minecraft:")
    if who not in (*VILLAGERS, TRADER):
        raise CompileError(f"no villager called \"{who}\"", a.node_of("villager"), suggest(who, (*VILLAGERS, TRADER)) or "use one of: " + ", ".join((*VILLAGERS, TRADER)))
    w = d.must(a, "wants")
    wants = [stack(d, ctx, x, "`wants`") for x in (w.elts if isinstance(w, ast.List) else [w])]
    if not 1 <= len(wants) <= 2:
        raise CompileError("`wants` is one thing, or a list of two: a villager has two slots for the price", w, "for example wants=[(Items.EMERALD, 5), Items.BOOK]")
    gives = stack(d, ctx, d.must(a, "gives"), "`gives`")
    emerald = "minecraft:emerald"
    buys = gives["id"] == emerald and all(x["id"] != emerald for x in wants)
    level, rare = a.const("level", "int"), a.const("rare", "bool", False)
    if who == TRADER:
        if level is not None:
            raise CompileError("the wandering trader has no levels", a.kw["level"], "leave `level` out; rare=True puts it among the special things")
        if rare and buys:
            raise CompileError("`rare` is for things the wandering trader sells", a.kw["rare"])
        group = "buying" if buys else "uncommon" if rare else "common"
        xp = 1
    else:
        if "rare" in a.kw:
            raise CompileError("`rare` is only for the wandering trader", a.kw["rare"], "for a villager, a higher level makes a trade later to get")
        level = 1 if level is None else level
        if not 1 <= level <= 5:
            raise CompileError("`level` is from 1 (novice) to 5 (master)", a.kw["level"])
        group = f"level_{level}"
        xp = (BUYING if buys else SELLING)[level - 1]
    uses, xp, discount = a.const("uses", "int", 16 if buys else 12), a.const("xp", "int", xp), a.const("discount", "float", 0.05)
    for name, v, low in (("uses", uses, 1), ("xp", xp, 0), ("discount", discount, 0)):
        if v < low:
            raise CompileError(f"`{name}` can't be less than {low}", a.kw[name])
    body = {"wants": wants[0], "gives": gives, "max_uses": uses, "xp": xp, "reputation_discount": discount}
    if len(wants) == 2:
        body["additional_wants"] = wants[1]
    first = n = a.const("id", "str") or f"{who}_{gives['id'].split(':')[1].replace('/', '_')}"
    i = 2
    while ("trade", n) in d.taken:
        if "id" in a.kw:
            break                           # claim() says there are two
        n, i = f"{first}_{i}", i + 1
    d.claim("trade", d.check_id(n, node), node)
    a.done()
    d.a.data(f"villager_trade/{n}", body)
    d.a.tag(f"minecraft:villager_trade/{who}/{group}", f"{d.modid}:{n}")
