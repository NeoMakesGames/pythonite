@mod.test(seconds=10)
async def mixins(test):
    w = test.world
    c = w.spawn("creeper", test.at(3, 1, 3))
    assert isinstance(c, Creeper) and c.get_max_health() == 40
    c.health = 10
    c.heal(2)
    assert c.health == 13
    pos = c.pos
    c.explode_creeper()
    assert c.is_removed()
    await ticks(5)
    assert any("Cake" in e.name for e in w.entities_near(pos, 3)), str([e.name for e in w.entities_near(pos, 3)])
