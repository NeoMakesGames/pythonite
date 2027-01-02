# 3. Blocks

## A simple block

```python
from pythonite import *

mod = Mod()

RUBY = mod.item()
RUBY_BLOCK = mod.block(hardness=5, tool="pickaxe", level="iron", sound="metal")
RUBY_LAMP = mod.block(light=15, sound="glass")
MAGIC_GLASS = mod.block(transparent=True, sound="glass")
```

This makes the block and the item you place it with. `hardness` is how long it takes to break: dirt is 0.5, stone 1.5 and obsidian 50. With `level="iron"` it only drops when mined with an iron pickaxe or better.

The picture is `textures/ruby_block.png`. For different sides:

```python
CRATE = mod.block("fancy_crate", texture={"side": "crate_side", "top": "crate_top"}, tool="axe", sound="wood")
```

![Several blocks made with mod.block in a row](../images/blocks.png)

## What it drops

A block drops itself. Change that with `drops`:

```python
RUBY_ORE = mod.block(hardness=3, tool="pickaxe", level="iron", drops=RUBY)
CLOUD = mod.block(hardness=0.1, sound="wool", drops=None)
mod.ore(RUBY_ORE, size=6, per_chunk=8, y=(-64, 32))
```

`mod.ore` puts the ore underground in new parts of the world, here in veins of about 6 blocks, 8 times per chunk, between heights -64 and 32. A block with "ore" in its name also follows Fortune and Silk Touch when `drops` is another item.

## Slabs, stairs, fences, walls and doors

```python
MARBLE = mod.block(tool="pickaxe")
SLAB, STAIRS, FENCE, WALL, DOOR = mod.block_set(MARBLE)
```

That is five more blocks that look like marble, sound like it and are as hard: `marble_slab`, `marble_stairs`, `marble_fence`, `marble_wall` and `marble_door`. They behave like the game's own: two slabs make a full block, stairs turn corners, fences and walls join up, and doors open.

Each has its crafting recipe, and what is made of a pickaxe block can be cut in a stonecutter too. Leave the recipes out with `recipe=False`.

If you only want one kind, ask for it:

```python
STEEL_BLOCK = mod.block(tool="pickaxe", sound="metal")
VAULT_DOOR = mod.door(STEEL_BLOCK, id="vault_door", needs_redstone=True)
GLOW_STAIRS = mod.stairs("glowstone")      # blocks of the game work too
```

The name comes from the block: `ruby_block` gives `ruby_slab`, `marble_bricks` gives `marble_brick_slab` and `maple_planks` gives `maple_slab`. Change it with `id=` and `name=`.

A door is drawn from the block's picture, with a window and a handle. To draw your own, save `textures/vault_door_top.png` and `textures/vault_door_bottom.png`, and `textures/vault_door.png` for the item. The other kinds take `texture=` if they should look different from the block.

What you add with `on_use`, `on_step` and the like stays with the full block.

## Blocks that do things

Like items, a function under `@mod.block()` runs on right-click:

```python
@mod.block(sound="slime", hardness=0.5)
def trampoline(player: Player, world: World, pos: BlockPos):
    player.tell("Jump on me!")


@trampoline.on_step
def bounce(entity: Entity):
    entity.launch(0, 1.2, 0)


@CLOUD.on_place
def cloud_placed(player: Player, world: World, pos: BlockPos):
    world.particles("cloud", pos, count=30)
```

| | |
|---|---|
| `on_use` | right-click |
| `on_step` | something stands on it |
| `on_touch` | something is inside it (use `solid=False`) |
| `on_place`, `on_break` | a player places or breaks it |
| `on_shot` | an arrow or other projectile hits it |
| `on_random_tick` | now and then, the way crops grow |
| `on_neighbor_change` | a block next to it changed; good for redstone |
| `on_tick` | after you ask with `world.schedule_tick(pos, BLOCK, 20)` |

All of them can receive `world`, `pos` and `state`.

## Changing the world

```python
@mod.item()
def builder(player: Player, world: World):
    corner = player.block_pos.up(5)
    world.fill(corner, corner + (4, 4, 4), "glass")
    world.set_block(corner + (2, 2, 2), RUBY_LAMP)


@mod.item()
def sponge_wand(player: Player, world: World):
    removed = 0
    for pos in player.block_pos.sphere(6):
        if world.get_block(pos) == "water":
            world.set_block(pos, "air")
            removed += 1
    player.actionbar(f"Removed {removed} blocks of water")
```

You can write a game block as `"glass"` or `Blocks.GLASS`. A misspelled id is an error when you build, not a surprise in the game. To look for ids, use `pythonite find glass`.

## Liquids

Acid, molten metal, slime: one line makes a liquid that flows, with a bucket to carry it.

```python
ACID = mod.liquid("acid", color=0x60E020, damage=2, death="dissolved in acid")
MOLTEN_IRON = mod.liquid("molten_iron", like="lava", color=0xFF8030, cools_into=Blocks.IRON_BLOCK)

mod.shapeless(ACID.bucket, [Items.BUCKET, Items.SLIME_BALL])


@ACID.on_touch
def fizz(entity: Entity, world: World, pos: BlockPos):
    if world.time % 5 == 0:
        world.particles("smoke", entity.block_pos)
```

`like="water"` is the start: it runs seven blocks, and you can swim and drown in it. `like="lava"` is thick, glows and burns. Both can be changed, for example with `spread=2`, `light=10` or `fire=0`; all options are in the [reference](../reference.md#modliquid). `cools_into` is the block it hardens to when water touches it.

While you have no pictures, Pythonite draws them in your `color`. For your own, save `textures/acid.png`, `textures/acid_flow.png` and `textures/acid_bucket.png`.

A liquid is also a block, so `world.set_block(pos, ACID)` places it.

## Blocks with states

A lamp that can be on or off is one block with two *states*. For this you write a class, the way the game does, so this is your first look at Minecraft's own code. It is fine to skip it and come back after [chapter 10](10-minecraft-classes.md).

```python
from net.minecraft.world.level.block.state.properties import BooleanProperty


@mod.block(sound="metal", texture="redstone_lamp_off")
class Switch(Block):
    ON = BooleanProperty.create("on")

    def __init__(self, properties):
        super().__init__(properties)
        self.register_default_state(self.default_block_state().set_value(Switch.ON, False))

    def create_block_state_definition(self, builder):
        builder.add(Switch.ON)

    def use_without_item(self, state: BlockState, level: World, pos: BlockPos, player: Player, hit):
        level.set_block(pos, state.cycle(Switch.ON))
        return True

    def is_signal_source(self, state: BlockState):
        return True

    def get_signal(self, state: BlockState, level, pos: BlockPos, direction: Direction):
        return 15 if state.get_value(Switch.ON) else 0
```

To give each state its own look, put a file at `resources/assets/<your mod>/blockstates/switch.json`. Files in `resources/` win over the ones Pythonite makes.

Next: [Recipes and treasure](04-recipes.md)
