@mod.test(seconds=8)
async def saving(test):
    w, p = test.world, test_player(test)
    test.use_item(p, fireball_staff)
    assert MANA[p] == 80
    await sleep(1.2)
    assert MANA[p] >= 85
    for n, b in enumerate([COUNTER, BIG_CHEST]):
        w.set_block(test.at(2 + n, 1, 2), b)
        test.use_block(BlockPos(2 + n, 1, 2), p)
    c = w.get_block_entity(test.at(2, 1, 2))
    assert isinstance(c, CounterEntity) and c.clicks == 1 and c.last_player == p.name
    test.use_item(p, backpack)
    test.use_item(p, jump_boots)
    assert p.velocity.y > 1
