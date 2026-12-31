@mod.test(seconds=10)
async def creatures(test):
    w, p = test.world, test_player(test)
    test.use_item(p, army_horn)
    from_horn = [e for e in p.nearby(8) if e.name.startswith("Guard")]
    assert len(from_horn) == 5
    for e in from_horn:
        assert isinstance(e, LivingEntity) and e.health == 40
        e.discard()
    z = w.spawn(RubyZombie, test.at(4, 1, 4))
    assert z.health == 60
    for i in range(5):
        z.invulnerable_time = 0
        z.damage(1)
    assert z.rage == 5 and "Angry" in z.name and z.get_attribute("movement_speed") >= 0.45
    z.kill()
    g = w.spawn(Goblin, test.at(5, 1, 5))
    JumpGoal(g).start()
    assert g.velocity.y > 0.5
    g.discard()
    cow = w.spawn("cow", test.at(2, 1, 2))
    cow.add_effect(bleeding, 5, level=2)
    await sleep(2.5)
    assert cow.health <= 6, f"{cow.health}"
    star = w.spawn(Star, test.at(6, 1, 6))
    await ticks(40)
    assert star.is_alive() and star.tick_count > 30
    star.discard()
