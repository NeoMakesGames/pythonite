# 10. Minecraft's own classes

Everything until now used shortcuts. Under them is the whole game: about 10,000 classes, and you can use all of them. This is how you make mods that nobody planned a shortcut for.

There is no wall between the two. `player` was always Minecraft's real `Player` object, with a few helpers added.

## Finding things

Suppose you want creatures to stop being able to see. Ask Pythonite what a `Mob` can do:

```
$ pythonite show Mob ai
Mob (from pythonite; in Java it is net.minecraft.world.entity.Mob)

Mob
  set_no_ai(flag: bool)
  is_no_ai() -> bool
```

```python
from pythonite import *

mod = Mod()


@mod.item()
def statue_wand(player: Player):
    target = player.looking_at_entity(20)
    if isinstance(target, Mob):
        target.set_no_ai(True)
```

- `pythonite show Player` lists everything a class has. Add a word to filter: `pythonite show Player sleep`.
- `pythonite find lightning` searches classes and ids by name, and prints the `import` line you need.
- Your editor completes the same names after you write a dot.

## Names

Minecraft is written in Java, where names look like `setNoAi`. In Pythonite they follow Python's style, `set_no_ai`. Both work.

Getters and setters become plain attributes:

| Java | Pythonite |
|---|---|
| `player.getHealth()` | `player.health` |
| `player.setHealth(10)` | `player.health = 10` |
| `entity.isInWater()` | `entity.in_water` or `entity.is_in_water()` |
| `new ItemStack(item, 3)` | `ItemStack(item, 3)` |
| `x -> x.kill()` | `lambda x: x.kill()` |
| `stack.is(TAG)` | `stack.is_(TAG)` because `is` is a Python word |
| `Zombie.class` | `Zombie` |
| `null` | `None` |

So you can follow almost any Java tutorial for Fabric. [Coming from Java](../from-java.md) has the full list.

## Importing

```python
from net.minecraft.world.entity.animal.pig import Pig
from net.minecraft.world.entity.vehicle.boat import Boat
from net.minecraft.world.phys import AABB


@mod.item()
def pig_counter(player: Player, world: World):
    box = AABB(player.block_pos).inflate(30)
    pigs = world.get_entities_of_class(Pig, box)
    player.tell(f"{len(pigs)} pigs nearby")
```

`from pythonite import *` already gives you the common ones: `Player`, `Entity`, `LivingEntity`, `Mob`, `Item`, `ItemStack`, `Items`, `Block`, `Blocks`, `BlockPos`, `Vec3`, `Direction`, `World` and others.

If you use a class without importing it, the error tells you the line to add.

## Extending a class

To change how something works, extend its class and write the methods you want to be different. You saw this with creatures and blocks. It works for all of them:

```python
from net.minecraft.world.entity.projectile.throwableitemprojectile import Snowball
from net.minecraft.world.phys import BlockHitResult


class TeleportSnowball(Snowball):
    def on_hit_block(self, hit: BlockHitResult):
        super().on_hit_block(hit)
        thrower = self.owner
        if thrower:
            thrower.teleport(hit.block_pos.up())


@mod.item(max_count=16)
def teleport_ball(player: Player, world: World, stack: ItemStack):
    ball = TeleportSnowball(world, player, stack)
    ball.shoot_from_rotation(player, player.x_rot, player.y_rot, 0, 1.5, 0)
    world.add_fresh_entity(ball)
    stack.shrink(1)
```

`super()` runs the original. If you write a method that must exist for a class to work and forget it, the error lists what is missing.

How do you know that `on_hit_block` exists? `pythonite show Snowball hit`, and reading the game. An IDE such as IntelliJ, or a site with the decompiled classes, shows how Minecraft does it. Copying the way the game does something similar is what most modders do.

## Private things

Java can hide fields and methods. When you use one that is private or can't be changed, Pythonite opens it for you with an *access widener*, the official Fabric way:

```python
from net.minecraft.world.entity.monster import Creeper


@mod.on.entity_load
def fast_creepers(entity: Entity):
    if isinstance(entity, Creeper):
        entity.max_swell = 5
        entity.explosion_radius = 6
```

Next: [Changing the game itself](11-mixins.md)
