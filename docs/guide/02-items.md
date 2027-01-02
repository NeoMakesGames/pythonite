# 2. Items

## A simple item

```python
from pythonite import *

mod = Mod()

RUBY = mod.item()
```

The variable's name becomes the id, so this is `ruby`, called "Ruby" in the game. Give more details when you want them:

```python
MAGIC_DUST = mod.item(
    name="Dust of the Ancients",
    rarity="epic",
    max_count=16,
    glint=True,
    tooltip=["&7Found in old temples", "&5It hums quietly"],
)
```

`glint` is the shine of enchanted items. All the options are in the [reference](../reference.md#moditem).

## Give it a picture

Save a PNG of 16 by 16 pixels as `textures/ruby.png`. Any pixel art program works: Aseprite, Piskel, GIMP or Paint.NET. Keep the background transparent.

Until you draw one, Pythonite makes a stand-in picture so that you can test, and tells you which ones are missing:

```
Using stand-in pictures for:
  textures/item/ruby.png
  textures/item/magic_dust.png
```

Save your picture at that path. `textures/ruby.png` works too, but two different pictures can have the same name, such as the item and the worn layer of armor leggings, and the longer path tells them apart.

## Food

The number is how many half drumsticks it fills:

```python
RUBY_PIE = mod.food(food=8)
COOKIE = mod.food("sky_cookie", food=Food(2, 0.3, always_edible=True))


@COOKIE.on_eat
def ate_cookie(player: Player):
    player.add_effect("levitation", 3)
    player.add_effect("slow_falling", 10)
```

`@COOKIE.on_eat` adds something that happens to an item you already have. This works for every item made with `mod.`:

| | |
|---|---|
| `on_use` | right-click |
| `on_use_block` | right-click on a block; also gives `pos` and `side` |
| `on_use_entity` | right-click on a creature; also gives `target` |
| `on_hit` | hitting a creature; gives `attacker` and `target` |
| `on_eat` | after eating it |
| `on_mine` | after breaking a block with it |
| `on_tick` | 20 times a second while someone carries it; gives `holder` |

## Tools and weapons

```python
RUBY_METAL = mod.tool_material("ruby", durability=1800, speed=9, damage=3.5, repair=RUBY)

RUBY_SWORD = mod.sword(material=RUBY_METAL)
RUBY_PICKAXE = mod.pickaxe(material=RUBY_METAL)
WOODEN_SPOON = mod.shovel(material="wood", name="Giant Spoon")


@RUBY_SWORD.on_hit
def sword_hit(attacker: LivingEntity, target: LivingEntity, world: World):
    target.set_on_fire(4)
    world.particles("flame", target, count=20)
```

`world.particles("flame", target)` wants a position, and `target` is a creature. Pythonite uses the position of the creature. It does the same with other things: you can write `"flame"` where the game wants a particle, `RUBY` where it wants a stack, and `(0, 64, 0)` where it wants a position.

## Armor

One line makes four pieces:

```python
HELMET, CHESTPLATE, LEGGINGS, BOOTS = mod.armor("ruby", defense=[3, 8, 6, 3], toughness=2, repair=RUBY)
```

The pictures for the inventory are `textures/ruby_helmet.png` and so on. What you see on the player's body is `textures/entity/equipment/humanoid/ruby.png` (64 by 32 pixels), and `humanoid_leggings/ruby_leggings.png` for the legs. The easiest way to start is to copy a game texture with the same shape.

## Items that remember

Two wands of the same kind can have different contents. `read` and `write` store small values on one stack:

```python
@mod.item(max_count=1)
def soul_jar(player: Player, stack: ItemStack):
    player.tell(f"This jar holds {stack.read('souls', 0)} souls")


@soul_jar.on_hit
def collect(attacker: LivingEntity, target: LivingEntity, stack: ItemStack):
    souls = stack.read("souls", 0) + 1
    stack.write("souls", souls)
    stack.name = f"Soul Jar ({souls})"
```

The second value of `read` is what you get when nothing was written yet.

## Your own creative tab

```python
MAGIC = mod.tab("magic", name="Magic", icon=MAGIC_DUST)
WAND = mod.item("plain_wand", tab="magic")
```

Without `tab`, things go to a tab with your mod's name. You can use the game's tabs too: `tab="minecraft:combat"`.

Next: [Blocks](03-blocks.md)
