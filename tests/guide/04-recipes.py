@mod.test
def recipes(test):
    p = test_player(test)
    p.give(RUBY, 3)
    test.use_item(p, gem_finder)
    assert ItemStack("diamond").is_(GEMS) and ItemStack(RUBY).is_(GEMS) and not ItemStack("dirt").is_(GEMS)
    ids = {str(r.id().identifier()) for r in server().recipe_manager.get_recipes()}
    for r in ["ruby_sword", "ruby_torch", "ruby", "ruby_from_smelting", "ruby_from_blasting"]:
        assert "doc:" + r in ids, r
    FIRST_RUBY.take(p)
    p.inventory.add(ItemStack(RUBY))
    p.container_menu.broadcast_changes()
    SECRET.give(p)
    assert SECRET.has(p) and not zombie_slayer.has(p)


from net.minecraft.world.entity.npc.villager import AbstractVillager


def offers(p: Player, pos: BlockPos, villager: str, level: int = 1) -> list[str]:
    """What a new villager of this kind offers, as "3 emerald -> 1 ruby"."""
    data = "NoAI:1b,Tags:['shop']"
    if villager != "wandering_trader":
        data += f",VillagerData:{{profession:'minecraft:{villager}',level:{level},type:'minecraft:plains'}}"
    kind = villager if villager == "wandering_trader" else "villager"
    server().run(f"summon {kind} {pos.x} {pos.y} {pos.z} {{{data}}}")
    out: list[str] = []
    for e in p.nearby(8):
        if isinstance(e, AbstractVillager) and "shop" in e.entity_tags():
            for o in e.offers:
                a, b, r = o.base_cost_a, o.cost_b, o.result
                price = f"{a.count} {a.item}" + (f" + {b.count} {b.item}" if not b.is_empty() else "")
                out.append(f"{price} -> {r.count} {r.item}")
            e.discard()
    return out


@mod.test(seconds=30)
def trades(test):
    p = test_player(test)
    at = test.at(2, 1, 2)
    p.teleport(at.x, at.y, at.z)
    # a villager picks 2 of the trades of a level, so ask many villagers
    wanted = {("farmer", 1): "3 minecraft:emerald -> 1 doc:ruby", ("farmer", 2): "4 doc:ruby -> 1 minecraft:emerald",
              ("toolsmith", 4): "5 doc:ruby + 1 minecraft:stick -> 1 doc:ruby_sword",
              ("wandering_trader", 1): "8 minecraft:emerald -> 1 doc:ruby_torch"}
    for (villager, level), offer in wanted.items():
        seen: set[str] = set()
        for i in range(300):
            seen |= set(offers(p, at, villager, level))
            if offer in seen:
                break
        assert offer in seen, f"{villager} {level}: {seen}"
