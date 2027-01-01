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
