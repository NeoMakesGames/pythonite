@mod.test
def events(test):
    w, p = test.world, test_player(test)
    p.health = 3
    s = server()
    src = p.create_command_source_stack().with_suppressed_output()
    s.commands.perform_prefixed_command(src, "heal")
    assert p.health == 20
    s.commands.perform_prefixed_command(src, "home go")
    s.commands.perform_prefixed_command(src, "home set")
    assert HOME[p] == p.block_pos
    p.teleport(p.pos + (3, 0, 3))
    s.commands.perform_prefixed_command(src, "home go")
    assert HOME[p] == p.block_pos
    cow = w.spawn("cow", test.at(2, 1, 2))
    p.hurt_server(w, w.damage_sources().fall(), 5)
    assert p.health == 20
    cow.hurt_server(w, w.damage_sources().fall(), 5)
    assert cow.health == 5
