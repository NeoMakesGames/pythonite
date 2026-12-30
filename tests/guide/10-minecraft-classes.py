@mod.test(seconds=10)
async def classes(test):
    w, p = test.world, test_player(test)
    pig = w.spawn("pig", test.at(2, 1, 2))
    test.use_item(p, pig_counter)
    p.set_no_gravity(True)
    start = p.pos
    p.x_rot = 90.0
    test.use_item(p, teleport_ball)
    assert any(isinstance(e, TeleportSnowball) for e in p.nearby(3))
    p.pos = start + (0, 3, 0)
    await sleep(1.5)
    assert p.y < start.y + 2, f"{p.y} {start.y}"
    c = w.spawn("creeper", test.at(3, 1, 3))
    assert isinstance(c, Creeper) and c.max_swell == 5
    c.discard()
