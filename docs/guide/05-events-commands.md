# 5. Events and commands

## When something happens

`@mod.on.` runs your function when something happens in the world, whatever item or block was involved:

```python
from pythonite import *

mod = Mod()


@mod.on.player_join
def welcome(player: Player):
    player.title("Welcome!", player.name)
    player.server.broadcast(f"&a{player.name} is here")


@mod.on.player_kill
def reward(player: Player, target: LivingEntity):
    player.give_xp(5)
    player.actionbar(f"You defeated {target.name}")


@mod.on.block_broken
def lucky(player: Player, world: World, pos: BlockPos, state: BlockState):
    if state == "stone" and random.random() < 0.01:
        world.drop("diamond", pos)
```

`random` and `math` work the way they do in Python, once you import them at the top of the file:

```python
import random
```

## Stopping it from happening

Some events come *before* the thing happens. Return `False` to stop it:

```python
@mod.on.entity_hurt
def no_fall_damage(entity: LivingEntity, source: DamageSource, amount: float):
    if isinstance(entity, Player) and source.get_msg_id() == "fall":
        return False


@mod.on.block_break
def protect_spawn(player: Player, world: World, pos: BlockPos):
    if pos.distance(world.get_respawn_data().pos()) < 16 and not player.creative:
        player.tell("&cYou can't build here")
        return False
```

The [reference](../reference.md#events) lists every event and what it gives you. If you ask for something that an event doesn't have, the error lists what it does have.

There are hundreds more. Any event of the Fabric API works with `@mod.on(...)`:

```python
from net.fabricmc.fabric.api.entity.event.v1 import EntityElytraEvents


@mod.on(EntityElytraEvents.ALLOW)
def no_elytra(entity: LivingEntity):
    return entity.y < 200
```

## Commands

The parameters of the function become the arguments of the command. What you return is the answer.

```python
@mod.command
def heal(player: Player):
    player.health = player.max_health
    return "&aGood as new"


@mod.command(permission="op")
def smite(player: Player, target: Player, times: int = 1):
    for i in range(times):
        target.world.strike_lightning(target)
    return f"{target.name} was struck {times} times"


@mod.command("home set")
def home_set(player: Player):
    HOME[player] = player.block_pos
    return "Home saved"


@mod.command("home go")
def home_go(player: Player):
    home = HOME[player]
    if home is None:
        return "&cYou have no home yet"
    player.teleport(home)
    return "Welcome home"


HOME = mod.data("home", type=BlockPos)
```

These are `/heal`, `/smite Alex 3`, `/home set` and `/home go`. Minecraft checks what the player types and completes names by itself, because the types say what is expected: `int`, `float`, `str`, `bool`, `Player`, `list[Player]`, `Entity`, `BlockPos`, `Item`, `Block` and `EntityType` all work. A parameter with a default value is optional.

`permission="op"` is for commands that would let anyone cheat. `HOME` is explained in [chapter 7](07-saving.md).

Next: [Time](06-time.md)
