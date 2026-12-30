@mod.test
def items(test):
    p = test_player(test)
    cow = test.world.spawn("cow", test.at(2, 1, 2))
    RUBY_SWORD.hurt_enemy(ItemStack(RUBY_SWORD), cow, p)
    assert cow.is_on_fire()
    test.use_item(p, soul_jar)
    soul_jar.hurt_enemy(p.held_item, cow, p)
    soul_jar.hurt_enemy(p.held_item, cow, p)
    assert p.held_item.read("souls", 0) == 2 and p.held_item.name == "Soul Jar (2)"
    COOKIE.finish_using_item(ItemStack(COOKIE), test.world, p)
    assert p.has_effect("levitation")
    assert ItemStack(RUBY_SWORD).max_damage == 1800
    assert ItemStack(MAGIC_DUST).max_stack_size == 16
