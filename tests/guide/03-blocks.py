@mod.test
async def blocks(test):
    w, p = test.world, test_player(test)
    pos = test.at(3, 1, 3)
    w.set_block(pos, Switch)
    assert w.get_signal(pos, "up") == 0
    test.use_block(BlockPos(3, 1, 3), p)
    assert w.get_signal(pos, "up") == 15
    w.set_block(pos, trampoline)
    cow = w.spawn("cow", pos.up())
    trampoline.step_on(w, pos, w.get_state(pos), cow)
    assert cow.velocity.y > 1
    w.set_block(pos, RUBY_ORE)
    assert not RUBY_ORE.default_block_state().is_air()
    w.set_block(pos.up(2), "water")
    p.teleport(pos)
    test.use_item(p, sponge_wand)
    assert w.get_block(pos.up(2)) == "air"
    test.use_item(p, builder)
    assert w.get_block(p.block_pos.up(5)) == "glass"
    assert w.get_state(p.block_pos.up(7) + (2, 0, 2)).get_light_emission() == 15
