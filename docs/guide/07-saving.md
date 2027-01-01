# 7. Saving things

A normal variable is forgotten when the game closes, and it is the same one for all players. There are three ways to remember more, depending on who the value belongs to.

## On players and creatures

`mod.data` is a value that every player has:

```python
from pythonite import *

mod = Mod()

MANA = mod.data("mana", 100)
FRIENDS = mod.data("friends", [], type=list[str])
HOME = mod.data("home", type=BlockPos)


@mod.item()
def fireball_staff(player: Player, world: World):
    if MANA[player] < 20:
        player.actionbar("&9Not enough mana")
        return
    MANA[player] -= 20
    player.shoot("small_fireball", speed=1.5)


@mod.every(seconds=1)
def recharge(server: Server):
    for player in server.players:
        MANA[player] = min(100, MANA[player] + 5)
```

It looks like a dictionary, and it is saved with the world. The first value is what everyone starts with. Without one, say the type: it then starts empty (`0`, `False`, `""`, or an empty list or dictionary). A thing like `mod.data("home", type=BlockPos)` starts as `None`, and so does `type=int | None`.

It also works on creatures, worlds, chunks and block entities: `ANGER[zombie] = 5`, or `ROUND[world] += 1`.

Options: `saved=False` forgets it when the player leaves, `keep_on_death=False` resets it when they die, and `synced=True` lets the player's screen see it, which [chapter 9](09-screen.md) needs.

## In a block

A block that remembers something needs a *block entity*, a small object for each placed block. Fields written as `saved[...]` are stored with the world:

```python
class CounterEntity(BlockEntity):
    clicks: saved[int] = 0
    last_player: saved[str] = "nobody"


COUNTER = mod.block(entity=CounterEntity)


@COUNTER.on_use
def count(player: Player, world: World, pos: BlockPos):
    counter = world.get_block_entity(pos)
    if isinstance(counter, CounterEntity):
        counter.clicks += 1
        player.tell(f"{counter.clicks} clicks. Before you: {counter.last_player}")
        counter.last_player = player.name
        counter.set_changed()
```

`set_changed()` tells the game that the block must be saved. The `isinstance` check is needed because `get_block_entity` could return any kind: after it, Pythonite knows that `counter` is a `CounterEntity`.

If the class has a `def tick(self):`, it runs 20 times a second for each placed block. `self.level` is the world and `self.world_position` the place.

## Showing what a block holds

Give the block entity a `draw(self, pen)` to draw something on or above the block. The pen starts at the middle of the block's floor, so `y=1` is its top:

```python
import math


class PedestalEntity(BlockEntity):
    item: saved[ItemStack] = ItemStack.EMPTY

    def draw(self, pen: Pen):
        pen.move(y=1.4 + math.sin(pen.age * 0.1) * 0.1).turn(y=pen.age * 3).item(self.item, 0.8)


PEDESTAL = mod.block("pedestal", entity=PedestalEntity)


@PEDESTAL.on_use
def put_on(player: Player, world: World, pos: BlockPos):
    block = world.get_block_entity(pos)
    if isinstance(block, PedestalEntity):
        block.item = player.held_item.copy_with_count(1)
```

![A block with a diamond floating above it and a shining star on top](../images/block-draw.png)

The players see the `saved` fields, so `draw` can use them. Assigning one is enough. When you change what is inside a saved list, call `self.set_changed()`. [Creatures and effects](08-creatures.md#things-that-are-not-alive) shows what else a pen can do.

## Chests

`Storage` is a set of slots that players can open like a chest:

```python
class BigChestEntity(BlockEntity):
    items: saved[Storage] = Storage(54)


BIG_CHEST = mod.block(entity=BigChestEntity, tool="axe", sound="wood")


@BIG_CHEST.on_use
def open_chest(player: Player, world: World, pos: BlockPos):
    chest = world.get_block_entity(pos)
    if isinstance(chest, BigChestEntity):
        chest.items.open(player, "Big Chest")
```

The items are saved, and fall out when the block is broken. It works for players too, which makes a backpack:

```python
BACKPACK_ITEMS = mod.data("backpack", Storage(27))


@mod.item(max_count=1)
def backpack(player: Player):
    BACKPACK_ITEMS[player].open(player, "Backpack")
```

For a machine with its own slots, text and buttons, write a [container](09-screen.md#containers).

## Settings for players

`@mod.config` makes a file, `config/<your mod>.json`, that players can edit:

```python
@mod.config
class Settings:
    jump_height: float = 1.5
    greeting: str = "Hello"
    banned_items: list[str] = ["tnt"]


@mod.item()
def jump_boots(player: Player):
    player.launch(0, Settings.jump_height, 0)
    player.tell(Settings.greeting)
```

Next: [Creatures and effects](08-creatures.md)
