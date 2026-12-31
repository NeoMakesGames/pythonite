# 8. Creatures and effects

## Spawning and changing creatures

```python
from pythonite import *

mod = Mod()


@mod.item()
def army_horn(player: Player, world: World):
    for i in range(5):
        wolf = world.spawn("wolf", player.pos + (random.uniform(-3, 3), 0, random.uniform(-3, 3)))
        wolf.name = f"Guard {i + 1}"
        wolf.tame(player)
        wolf.add_effect("strength", 60, level=2)
        wolf.set_attribute("max_health", 40)
        wolf.health = 40


@mod.item()
def freeze_wand(player: Player):
    target = player.looking_at_entity(20)
    if isinstance(target, LivingEntity):
        target.add_effect("slowness", 5, level=10)
        target.damage(2, by=player)
        target.world.particles("snowflake", target, count=40)
```

`world.spawn("wolf", ...)` gives you a real `Wolf`, so `tame` works. With `looking_at_entity` it could be a boat or an arrow, so `isinstance` makes sure that it is alive first.

```python
import random
```

## Your own creature

Start from one that is close to what you want, and change it. A class that extends `Zombie` is already a working zombie:

```python
from net.minecraft.world.entity.monster.zombie import Zombie


@mod.entity(health=60, damage=6, speed=0.3, spawns_in="overworld")
class RubyZombie(Zombie):
    rage: saved[int] = 0

    def is_sun_sensitive(self):
        return False

    def hurt_server(self, level: World, source: DamageSource, damage: float):
        self.rage += 1
        if self.rage == 5:
            self.name = "&4Angry Zombie"
            self.set_attribute("movement_speed", 0.45)
        return super().hurt_server(level, source, damage)

    def die(self, source: DamageSource):
        super().die(source)
        self.world.explosion(self, power=2, break_blocks=False)
```

You get a spawn egg, and `spawns_in="overworld"` makes them appear at night by themselves. For your own look, save a picture as `textures/ruby_zombie.png` with the layout of the zombie texture. `RubyZombie` works anywhere a creature is expected: `world.spawn(RubyZombie, player)`.

![Two creatures made with classes, before giving them their own pictures](../images/creatures.png)

## Deciding what it does

A creature's behaviour is a list of *goals*. Smaller numbers are more important:

```python
from net.minecraft.world.entity.monster import Monster
from net.minecraft.world.entity.ai.goal import FloatGoal, MeleeAttackGoal, RandomLookAroundGoal, WaterAvoidingRandomStrollGoal
from net.minecraft.world.entity.ai.goal.target import NearestAttackableTargetGoal


@mod.entity(health=30, damage=4, size=(0.6, 1.4))
class Goblin(Monster):
    def register_goals(self):
        self.goal_selector.add_goal(0, FloatGoal(self))
        self.goal_selector.add_goal(2, MeleeAttackGoal(self, 1.2, False))
        self.goal_selector.add_goal(5, WaterAvoidingRandomStrollGoal(self, 1.0))
        self.goal_selector.add_goal(6, RandomLookAroundGoal(self))
        self.target_selector.add_goal(1, NearestAttackableTargetGoal(self, Player, True))
```

A creature that is not based on one with its own look is drawn as a person, with the picture `textures/goblin.png` laid out like the zombie's.

You can write goals too:

```python
from net.minecraft.world.entity.ai.goal import Goal


class JumpGoal(Goal):
    def __init__(self, goblin: Goblin):
        super().__init__()
        self.goblin = goblin

    def can_use(self):
        return self.goblin.on_ground() and random.random() < 0.02

    def start(self):
        self.goblin.launch(0, 0.6, 0)
```

and add it with `self.goal_selector.add_goal(3, JumpGoal(self))`.

## Things that are not alive

A class that extends `Entity` itself is something in the world that is not a creature: a magic circle, a floating stone, a meteor. It has no health and no goals. `tick` is what it does, and `draw` is what you see:

```python
@mod.entity(save=False)
class Star(Entity):
    def tick(self):
        super().tick()
        if self.tick_count == 100 and not self.world.is_client:
            self.world.explosion(self, power=2, break_blocks=False)
            self.discard()

    def draw(self, pen: Pen):
        grow = min(pen.age / 20, 1)
        pen.beam(20 * grow, 0.2, 0x44AAFF)
        for i in range(3):
            pen.turn(y=pen.age * 5 + i * 120).move(x=2, y=1).item("diamond", grow, bright=True)
        pen.move(y=1).glow(1.5 * grow, 0x44AAFF)


@mod.item()
def star_wand(player: Player, world: World):
    target = player.looking_at(30)
    if target:
        world.spawn(Star, target.up())
```

- `draw` runs for every picture on the screen, and `pen.age` counts ticks with decimals, so everything moves smoothly.
- `pen.move(...)` and `pen.turn(...)` give you another pen that is somewhere else or turned. The first one stays where it is.
- Besides `beam`, `glow` and `item` there are `flat` and `band` for your own shining pictures, `fire`, `shake` and `flash`. The [reference](../reference.md#pen) lists them all.
- `save=False` means that it is gone when you load the world again, which is right for short effects.
- `tick` runs on the server and on each player's computer. `not self.world.is_client` makes sure that the explosion happens once.

`pythonite template "Meteor Wand"` shows how far you can go with this: magic circles, a portal in the sky and a meteor, in one file.

![An octagram in a portal in the night sky, above a glowing magic circle](../images/meteor.png)

## Effects

A potion effect is a function that runs while someone has it:

```python
@mod.effect(kind="harmful", color=0xAA0000, every=1)
def bleeding(entity: LivingEntity, level: int):
    entity.damage(level)
    entity.world.particles("damage_indicator", entity, count=3)


@mod.item()
def poisoned_apple(player: Player):
    player.add_effect(bleeding, 8, level=2)
```

`level` is 1 for the normal strength. The icon is `textures/bleeding.png`, 18 by 18 pixels.

Next: [The player's screen](09-screen.md)
