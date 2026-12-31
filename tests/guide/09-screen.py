BAG = mod.data("bag", Storage(5))


@mod.container
def bag(menu):
    menu.slots(BAG[menu.player], 8, 20, columns=5)


def crusher_at(test: Test, pos: BlockPos) -> CrusherEntity:
    box = test.world.get_block_entity(pos)
    assert isinstance(box, CrusherEntity)
    return box


@mod.test
def items_move_by_shift_click(test):
    player = test_player(test)
    pos = test.at(1, 2, 2)
    test.world.set_block(pos, CRUSHER)
    crusher_menu.open(player, pos)
    box = test.world.get_block_entity(pos)
    assert isinstance(box, CrusherEntity)
    player.inventory.set_item(0, ItemStack(Items.COBBLESTONE, 5))
    player.inventory.set_item(1, ItemStack(Items.DIRT, 3))
    # own slots 0 and 1, inventory 2..28, hotbar 29..37
    test.shift_click(player, 29)
    assert box.items.get_item(0).count == 5 and player.inventory.get_item(0).is_empty()
    test.shift_click(player, 30)
    assert box.items.get_item(1).is_empty(), "nothing goes into the output"
    assert box.items.get_item(0).count == 5, "dirt is not accepted"
    test.shift_click(player, 0)
    assert box.items.get_item(0).is_empty() and player.count_item(Items.COBBLESTONE) == 5
    assert player.count_item(Items.DIRT) == 3


@mod.test(seconds=10)
async def buttons_run_on_the_server(test):
    player = test_player(test)
    pos = test.at(1, 2, 2)
    test.world.set_block(pos, CRUSHER)
    box = crusher_at(test, pos)
    box.items.set_item(0, ItemStack(Items.COBBLESTONE, 2))
    crusher_menu.open(player, pos)
    test.press(player, "Start")
    assert box.running
    await sleep(2.5)
    test.press(player, "Stop")
    assert not box.running
    assert box.items.get_item(1).count == 1 and box.items.get_item(0).count == 1


@mod.test
def bag_keeps_its_items(test):
    player = test_player(test)
    bag.open(player)
    player.inventory.set_item(0, ItemStack(Items.DIAMOND, 7))
    test.shift_click(player, 5 + 27)
    assert BAG[player].get_item(0).count == 7
