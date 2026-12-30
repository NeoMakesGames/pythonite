@mod.test(seconds=15)
async def cookbook(test):
    w, p = test.world, test_player(test)
    for item in [snow_wand, grapple, magnet, fire_starter]:
        test.use_item(p, item)
    assert ItemStack(HAMMER).is_("#pickaxes")
    # hammer
    c = test.at(4, 3, 4)
    w.fill(c + (-1, -1, -1), c + (1, 1, 1), "stone")
    stack = ItemStack(HAMMER)
    HAMMER.mine_block(stack, w, w.get_state(c), c, p)
    assert w.is_air(c + (1, 1, 1)) and not w.is_air(c + (1, -1, 1))
    assert stack.damage_value > 5
    w.fill(c + (-1, -1, -1), c + (1, 1, 1), "air")
    # frost armor
    p.set_item_slot("feet", ItemStack(FROST_BOOTS))
    await sleep(1.1)
    assert p.has_effect("speed")
    # teleporters
    a, b = test.at(1, 1, 5), test.at(5, 1, 5)
    for pos in [a, b]:
        w.set_block(pos, TELEPORTER)
        TELEPORTER.set_placed_by(w, pos, w.get_state(pos), p, ItemStack.EMPTY)
    e = w.get_block_entity(a)
    assert isinstance(e, TeleporterEntity) and e.target == b
    test.use_block(BlockPos(1, 1, 5), p)
    assert p.block_pos == b.up()
    # generator
    w.set_block(test.at(3, 1, 1), GENERATOR)
    await sleep(5.5)
    assert any("Cobble" in x.name for x in w.entities_near(test.at(3, 2, 1), 2))
    # seed, mine, money, boss
    w.set_block(test.at(1, 1, 1), magic_seed)
    test.random_tick(BlockPos(1, 1, 1))
    assert w.get_block(test.at(1, 4, 1)) == "oak_log"
    MONEY[p] = 50
    q = test_player(test)
    pay(p, q, 20)
    assert MONEY[p] == 30 and MONEY[q] == 20
    k = w.spawn(ZombieKing, test.at(4, 1, 4))
    k.start_seen_by_player(p)
    k.health = 150
    await sleep(0.2)
    assert k.bar is not None and k.bar.progress == 0.5
    k.discard()
    assert await cake_rain(q, 1) is None
