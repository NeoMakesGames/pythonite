from pythonite import *
from net.minecraft.core.registries import Registries

mod = Mod()

ACID = mod.liquid("acid", color=0x60E020, damage=2, death="dissolved in acid")
STEEL = mod.liquid("molten_steel", like="lava", color=0xFF7A30, cools_into=Blocks.IRON_BLOCK, flow_time=0.25)
GOO = mod.liquid("goo", spread=2, tags=["c:slime"])

TOUCHED: set[int] = set()

mod.shapeless(ACID.bucket, [Items.BUCKET, Items.SLIME_BALL])


@ACID.on_touch
def remember(entity):
    TOUCHED.add(entity.id)


def basin(test: Test, height: int = 2):
    """A stone floor and walls, so that nothing runs out of the test."""
    for x in range(7):
        for z in range(7):
            test.world.set_block(test.at(x, 1, z), Blocks.STONE)
            for y in range(2, 2 + height):
                if x in (0, 6) or z in (0, 6):
                    test.world.set_block(test.at(x, y, z), Blocks.GLASS)


def holds(test: Test, x: int, y: int, z: int, block: Block) -> bool:
    return test.world.get_block(test.at(x, y, z)) == block


@mod.test(seconds=10)
async def acid_hurts_and_tells_you(test: Test):
    basin(test)
    test.world.set_block(test.at(2, 2, 2), ACID)
    pig = test.world.spawn("pig", test.at(2, 2, 2))
    await ticks(25)
    assert pig.health < pig.max_health, str(pig.health)
    assert pig.id in TOUCHED


@mod.test(seconds=10)
async def molten_metal_burns(test: Test):
    basin(test)
    test.world.set_block(test.at(3, 2, 3), STEEL)
    pig = test.world.spawn("pig", test.at(3, 2, 3))
    await ticks(5)
    assert pig.is_on_fire() and pig.health < pig.max_health


@mod.test(seconds=20)
async def creatures_drown_in_what_is_like_water(test: Test):
    basin(test, 4)
    for x in range(1, 6):
        for z in range(1, 6):
            for y in range(2, 5):
                test.world.set_block(test.at(x, y, z), GOO)
    for x in range(1, 6):
        for z in range(1, 6):
            test.world.set_block(test.at(x, 5, z), Blocks.GLASS)       # a lid, or it swims up and breathes
    pig = test.world.spawn("pig", test.at(3, 2, 3))
    await ticks(60)
    assert pig.air_supply < pig.max_air_supply, str(pig.air_supply)


@mod.test(seconds=20)
async def it_flows_as_far_as_you_say(test: Test):
    basin(test)
    test.world.set_block(test.at(1, 2, 3), GOO)
    await ticks(60)
    assert holds(test, 3, 2, 3, GOO)
    assert holds(test, 4, 2, 3, Blocks.AIR), test.world.get_block(test.at(4, 2, 3))


@mod.test(seconds=10)
async def water_hardens_it(test: Test):
    basin(test)
    test.world.set_block(test.at(3, 2, 3), STEEL)
    test.world.set_block(test.at(4, 2, 3), Blocks.WATER)
    await ticks(5)
    assert holds(test, 3, 2, 3, Blocks.IRON_BLOCK), test.world.get_block(test.at(3, 2, 3))


@mod.test(seconds=10)
async def buckets_scoop_and_pour(test: Test):
    basin(test)
    player = test.player()
    p = test.at(1, 2, 1)
    test.world.set_block(p, ACID)
    got = ACID.pickup_block(player, test.world, p, test.world.get_state(p))
    assert got.item == ACID.bucket, str(got)
    assert holds(test, 1, 2, 1, Blocks.AIR)
    player.x_rot = 90
    test.use_item(player, ACID.bucket)
    assert holds(test, 1, 2, 1, ACID), test.world.get_block(p)
