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

You get a spawn egg, and `spawns_in="overworld"` makes them appear at night by themselves. For your own look, save a picture as `textures/ruby_zombie.png` with the layout of the zombie texture. A creature that extends `Monster` or `PathfinderMob` has no look of its own: until it has a picture it looks like a zombie, and the build says so. `RubyZombie` works anywhere a creature is expected: `world.spawn(RubyZombie, player)`.

![Two creatures made with classes, before giving them their own pictures](../images/creatures.png)

## Deciding what it does

A creature's behaviour is a list of *goals*. Name the ready-made ones it should have:

<!-- alone -->
```python
from net.minecraft.world.entity.monster import Monster


@mod.entity(health=30, damage=4, size=(0.6, 1.4),
            goals=["swim", "melee", "wander", "look_around", "target_players"])
class Goblin(Monster):
    pass
```

| Goal | What it does | Number |
|---|---|---|
| `swim` | keeps its head above water | 0 |
| `flee_players` | runs away from players who come close | 1 |
| `melee` | walks to its target and hits it (needs `damage=`) | 3 |
| `wander` | walks around | 6 |
| `watch_players` | looks at a player nearby | 7 |
| `look_around` | looks here and there | 8 |
| `fight_back` | makes whoever hurts it its target | 1 |
| `target_players` | makes a player it sees its target | 2 |

The smaller number wins when two goals want to walk or look. `fight_back` and `target_players` only choose the target, and their numbers count between the two of them. A creature also keeps the goals of what it extends, so a `Zombie` already hunts without any of these.

A creature that is not based on one with its own look is drawn as a person, with the picture `textures/goblin.png` laid out like the zombie's.

## Goals of your own

Put `@mod.goal` above a function that takes the creature. It is then used like Minecraft's goals, in `register_goals`:

<!-- alone -->
```python
from net.minecraft.world.entity.monster import Monster
from net.minecraft.world.entity.ai.goal import FloatGoal, MeleeAttackGoal


@mod.goal(cooldown=5, when=lambda mob, words: mob.target is not None)
def shout(mob, words: str = "Grr!"):
    mob.name = words
    mob.world.sound("entity.goat.screaming.ambient", mob, volume=2)


@mod.entity(health=30, damage=4)
class Goblin(Monster):
    def register_goals(self):
        self.goal_selector.add_goal(0, FloatGoal(self))
        self.goal_selector.add_goal(1, shout(self, "Mine!"))
        self.goal_selector.add_goal(2, MeleeAttackGoal(self, 1.2, False))
```

`shout(self, "Mine!")` does not shout. It makes the goal for this creature, the same way that `MeleeAttackGoal(self, 1.2, False)` does. What comes after the creature is up to you, and every creature can pass its own values.

For a creature that needs nothing more than a list, put the function in `goals=`. It gets its default values:

<!-- alone -->
```python
from net.minecraft.world.entity.monster import Monster
from net.minecraft.world.entity.animal.pig import Pig


@mod.goal(cooldown=5, when=lambda mob: mob.target is not None)
def shout(mob):
    mob.world.sound("entity.goat.screaming.ambient", mob, volume=2)


@mod.entity(health=30, damage=4, goals=["melee", "wander", "target_players", shout])
class Goblin(Monster):
    pass


@mod.entity(goals=["wander", "fight_back", shout])
class LoudPig(Pig):
    pass
```

Minecraft's own creatures can have it too. `give` gives it to one creature, and `take` takes it away:

<!-- alone -->
```python
from net.minecraft.world.entity.monster.zombie import Zombie


@mod.goal
def glow_at_night(mob):
    if mob.world.is_dark_outside():
        mob.add_effect("glowing", 2)


@mod.item()
def lantern_horn(player: Player, world: World):
    for zombie in player.nearby(16, Zombie):
        glow_at_night.give(zombie)
```

A creature keeps what it was given, also after the world is loaded again. With `mobs=`, every creature of those kinds has the goal from the start:

<!-- alone -->
```python
@mod.goal(cooldown=8, mobs=["cow", "sheep"])
def hop(mob):
    mob.launch(0, 0.5, 0)
```

A `def` happens at once. An `async def` goes on until it returns, so it can take its time:

<!-- alone -->
```python
from net.minecraft.world.entity import PathfinderMob


@mod.goal(2, cooldown=4, when=lambda mob: mob.target is not None and mob.distance(mob.target) > 5)
async def pounce(mob: PathfinderMob):
    mob.navigation.stop()
    mob.world.particles("angry_villager", mob, count=5)
    await sleep(0.5)
    if mob.target:
        way = (mob.target.pos - mob.pos).normalize()
        mob.launch(way.x, 0.5, way.z)
    await sleep(1)
```

- The number in `add_goal` says how important it is. For `goals=` and `give` it is the first number of `@mod.goal`, and 2 if you leave that out, which comes before `melee` and `wander`.
- `when=` says when it may start: a lambda that gets the creature, or the creature and all your values, or the name of a function above. It is not asked again while the goal goes on.
- `cooldown=` is how many seconds it waits after the end before it can start again. Each creature waits on its own.
- While an `async` goal goes on, goals with a bigger number don't walk or look around. A goal with a smaller number takes over, and the rest of the function is dropped. With `moves=False` it takes nothing over, and everything else goes on.
- A goal also ends when the creature dies.
- The creature is a `Mob`. A type hint such as `mob: PathfinderMob` or `mob: Goblin` says that the goal is only for those.
- What each creature has to remember goes in [`mod.data`](07-saving.md), because all of them run the same function.

A goal that only one creature has, and that uses its fields, can also be a method of its class. It takes only `self`:

<!-- alone -->
```python
from net.minecraft.world.entity.monster import Monster


@mod.entity(health=30, damage=4, goals=["melee", "target_players"])
class Bragger(Monster):
    boasts: int = 0

    @mod.goal(cooldown=10)
    def boast(self):
        self.boasts += 1
        self.name = f"Bragger, {self.boasts} times"
```

## Goals of Minecraft

Everything Minecraft's creatures do can be added in `register_goals`, and you can write a `Goal` class with all its methods:

```python
from net.minecraft.world.entity.monster import Monster
from net.minecraft.world.entity.ai.goal import Goal, LeapAtTargetGoal


@mod.entity(health=30, damage=4)
class Goblin(Monster):
    def register_goals(self):
        self.goal_selector.add_goal(2, LeapAtTargetGoal(self, 0.4))
        self.goal_selector.add_goal(3, JumpGoal(self))


class JumpGoal(Goal):
    def __init__(self, goblin: Goblin):
        super().__init__()
        self.goblin = goblin

    def can_use(self):
        return self.goblin.on_ground() and random.random() < 0.02

    def start(self):
        self.goblin.launch(0, 0.6, 0)
```

## Your own model and animations

Make the model in [Blockbench](https://www.blockbench.net) (the "Generic Model" format), paint it, and save the project as `models/crystal_golem.bbmodel` in your mod's folder. A creature with the same name uses it. There is nothing to export:

```python
from net.minecraft.world.entity.monster import Monster


@mod.entity(health=200, damage=12, speed=0.25)
class CrystalGolem(Monster):
    def hurt_server(self, level: World, source: DamageSource, damage: float):
        if self.health < 50:
            self.play("roar")
        return super().hurt_server(level, source, damage)
```

Animations with these names play by themselves:

| Name | When |
|---|---|
| `idle` | it stands (set it to Loop in Blockbench) |
| `walk` | it walks, as fast as its steps (Loop) |
| `attack` | it hits something |
| `hurt` | it is hit |
| `death` | it dies; without one, it tips over |

Every other animation plays when you say so, with `self.play("roar")`. Everyone nearby sees it.

- A bone called `head` looks where the creature looks.
- Keyframes can be linear, smooth (Catmull-Rom), Bezier or step, and a number can be a formula with `query.anim_time` and `math.sin`, `math.cos` and the like.
- Only cubes are used, not meshes. Keep "Embed Textures" on, which Blockbench does by itself.
- `@mod.entity(model="golem")` uses a model with another name, so that several creatures can share one.
- The hitbox follows the size of the model. `size=(width, height)` sets your own.
- A creature with a model can also have `draw(self, pen)`, for glow and other effects on top.
- `pen.model("crystal_golem", "walk")` draws a model anywhere a pen is.

![A golem made in Blockbench, playing its roar](../images/golem.png)

## A boss

`boss_bar=` gives a creature a health bar at the top of the screen. Players who are near see it, and the creature never despawns:

```python
from net.minecraft.world.entity.monster.zombie import Zombie


@mod.entity(health=300, damage=12, boss_bar="red")
class ZombieKing(Zombie):
    pass
```

`pythonite template "Crystal Boss"` puts it all together: a golem with a model, an altar that wakes it, a slam and flying crystals.

## Things that fly

A class that extends `Projectile` flies, falls a little, and is gone when it hits something:

```python
@mod.entity(gravity=0.01, item="amethyst_shard")
class Shard(Projectile):
    def on_hit_entity(self, hit):
        hit.entity.damage(6, by=self.owner)

    def on_hit_block(self, hit):
        self.world.particles("crit", self, count=10)


@mod.item()
def shard_wand(player: Player):
    player.shoot(Shard, speed=2)
```

- `item=` is what it looks like. Instead, write `draw(self, pen)`, or save a Blockbench model with its name.
- `gravity=0` flies straight. The normal value is 0.03, like a snowball.
- `on_hit_entity` and `on_hit_block` run on the server. `self.owner` is who shot it.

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
- `tick` runs on the server and on each player's computer. `not self.world.is_client` makes sure that the explosion happens once. So does `die`. On a player's computer `world.spawn`, `player.shoot` and `world.strike_lightning` add nothing, because the server's one appears there by itself.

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

## Potions

`mod.potion` makes an effect into a potion that players brew:

```python
@mod.effect(kind="beneficial", color=0x33CC66)
def frog_legs(entity: LivingEntity, level: int):
    entity.add_effect("jump_boost", 1.5, level=level + 1)


FROG_POTION = mod.potion(frog_legs, reagent="lily_pad")
```

Brew an awkward potion with a lily pad and you have a Potion of Frog Legs that lasts 3 minutes. As with the game's own potions, redstone makes it last longer, glowstone dust makes it stronger, gunpowder makes it a splash potion and dragon's breath a lingering one. All of them are in the creative inventory, and so are arrows tipped with it.

`seconds=` and `level=` change how long and how strong it is. `longer=False` and `stronger=False` leave out redstone and glowstone dust. With `base=FROG_POTION` another potion is brewed from this one. To give one away:

```python
@mod.item()
def frog_toe(player: Player):
    player.give(FROG_POTION.bottle())
    player.give(FROG_POTION.stronger.splash())
```

Next: [The player's screen](09-screen.md)
