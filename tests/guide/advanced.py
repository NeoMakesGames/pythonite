@mod.test
def advanced(test):
    p = test_player(test)
    r = p.shoot(ROCK)
    assert isinstance(r, Rock) and r.get_item().item == ROCK_ITEM
    test.world.set_block(test.at(1, 1, 1), PEDESTAL)
    p.give("diamond")
    test.use_block(BlockPos(1, 1, 1), p)
    e = test.world.get_block_entity(test.at(1, 1, 1))
    assert isinstance(e, PedestalEntity) and e.item.item == "diamond"
    test.world.set_block(test.at(3, 1, 3), trash_can)
    test.use_block(BlockPos(3, 1, 3), p)
    assert isinstance(p.container_menu, TrashMenu)
