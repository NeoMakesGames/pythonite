# 4. Recipes and treasure

```python
from pythonite import *

mod = Mod()

RUBY = mod.item()
RUBY_ORE = mod.block(tool="pickaxe", drops=RUBY)
RUBY_SWORD = mod.sword(material="diamond")
RUBY_TORCH = mod.item()
```

## Crafting

Draw the shape with letters, then say what each letter is. A space is an empty slot.

```python
mod.shaped(RUBY_SWORD, [
    "r",
    "r",
    "s",
], {"r": RUBY, "s": "stick"})

mod.shaped(RUBY_TORCH, ["r", "s"], {"r": RUBY, "s": "stick"}, count=4)
```

When the order doesn't matter:

```python
mod.shapeless(RUBY, [RUBY_ORE, "flint"], count=2)
```

An ingredient can be one of your items, a game item such as `"stick"` or `Items.STICK`, or a *tag*, a group of items. `"#planks"` is any kind of planks.

## Furnaces

```python
mod.smelt(RUBY_ORE, RUBY, xp=1.0, blasting=True)
```

`blasting=True` adds the blast furnace, which takes half as long.

## Your own groups

```python
GEMS = mod.tag("gems", [RUBY, "diamond", "emerald"])


@mod.item()
def gem_finder(player: Player):
    for i in range(9):
        stack = player.inventory.get_item(i)
        if stack.is_(GEMS):
            player.tell(f"Slot {i + 1} has {stack.count} gems")
```

Your group can be used in recipes as `"#yourmod:gems"`. To join one of the game's groups, use the `tags` option of an item or block: `mod.item(tags=["beacon_payment_items"])`.

## Treasure and drops

```python
mod.loot("chests/simple_dungeon", RUBY, chance=0.5, count=3)
mod.loot("entities/zombie", RUBY, chance=0.05)
```

The first one puts rubies in half of the dungeon chests. The second one makes one in 20 zombies drop one.

## Villager trades

```python
# a farmer sells a ruby for 3 emeralds
mod.trade("farmer", wants=(Items.EMERALD, 3), gives=RUBY)
# and later buys rubies back
mod.trade("farmer", wants=(RUBY, 4), gives=Items.EMERALD, level=2)
# two things as the price
mod.trade("toolsmith", wants=[(RUBY, 5), Items.STICK], gives=RUBY_SWORD, level=4, uses=3)
# the wandering trader
mod.trade("wandering_trader", wants=(Items.EMERALD, 8), gives=RUBY_TORCH, rare=True)
```

`wants` is what the player pays and `gives` is what they get. Write `(item, 5)` for more than one. `level` goes from 1, a new villager, to 5, a master.

A villager doesn't offer everything: it picks 2 of all the trades of its job and level, the game's and yours together. So break its workstation and place it again (before you trade with it) until yours comes up, or try another villager. A villager who already has a level keeps the trades it picked then.

## Anything else in JSON

Advancements, structures, biomes and enchantments are JSON files in Minecraft, with or without a mod. (For dimensions and biomes there are [`mod.dimension`](../cookbook.md#your-own-dimension) and [`mod.biome`](../cookbook.md#your-own-biome).) Put them in `resources/data/<your mod>/...` just like in a data pack, and they become part of your jar. The [Minecraft Wiki](https://minecraft.wiki/w/Data_pack) describes every kind, and sites such as [misode.github.io](https://misode.github.io) make them for you.

Next: [Events and commands](05-events-commands.md)
