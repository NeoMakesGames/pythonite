@mod.test(seconds=12)
async def time(test):
    p = test_player(test)
    p.set_no_gravity(True)
    test.use_item(p, delayed_jump)
    p.health = 10
    p.food = 20
    await sleep(2.2)
    assert p.velocity.y > 0.5, f"{p.velocity}"
    assert p.health > 10
    test.use_item(p, double_ring)
    test.use_item(p, fire_wave)
    await sleep(1.5)
    q = test_player(test)
    test.use_item(q, time_bomb)
    before = q.health
    await sleep(5.3)
    assert q.health < before
