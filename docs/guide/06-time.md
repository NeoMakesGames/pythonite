# 6. Time

The game thinks 20 times per second. Each of those steps is a *tick*. Your functions run inside a tick, so they have to be quick: `time.sleep(5)` would freeze the whole world for 5 seconds. Here is what to do instead.

## Waiting

Make the function `async` and use `await sleep(...)`. Everybody keeps playing while your function waits:

```python
from pythonite import *

mod = Mod()


@mod.item(cooldown=10)
async def time_bomb(player: Player, world: World):
    pos = player.block_pos
    for i in range(5, 0, -1):
        world.sound("block.note_block.hat", pos)
        player.title(f"&c{i}")
        await sleep(1)
    world.explosion(pos, power=5)
```

`await sleep(1)` waits one second, and `await ticks(1)` waits one tick, which is good for animations:

```python
@mod.item(cooldown=3)
async def fire_wave(player: Player, world: World):
    direction = player.look
    pos = player.pos
    for step in range(20):
        pos = pos + direction
        world.particles("flame", pos, count=8, spread=0.3)
        for entity in world.entities_near(pos, 1.5):
            if entity != player:
                entity.set_on_fire(3)
        await ticks(1)
```

If the player leaves in the middle, the rest of the function is dropped. You don't have to check that yourself.

`await` can't be used inside `try` or `with` blocks yet. Put the `try` inside another function and await that.

## Again and again

```python
@mod.every(seconds=1)
def regenerate(server: Server):
    for player in server.players:
        if player.food == 20 and player.health < player.max_health:
            player.heal(0.5)
```

`@mod.every(ticks=1)` runs on every tick. Keep those functions small.

If a function that runs again and again has a mistake that only shows while playing, such as an index past the end of a list, the game keeps running. The error goes to the log with the line, at most once in ten seconds. This goes for `@mod.every`, `@mod.on.tick`, `@mod.hud` and `@mod.key`.

## Just once, later

```python
@mod.item()
def delayed_jump(player: Player):
    player.tell("Get ready...")
    after(2, lambda: player.launch(0, 1.5, 0))
```

## Several things at the same time

Calling an `async` function starts it. If you don't `await` it, both go on together:

```python
async def ring(world: World, pos: Vec3, color: str):
    for i in range(10):
        world.particles(color, pos, count=20, spread=i / 3)
        await ticks(2)


@mod.item(cooldown=2)
async def double_ring(player: Player, world: World):
    ring(world, player.pos, "flame")
    ring(world, player.pos, "soul_fire_flame")
    await sleep(1)
    player.tell("Both rings are done")
```

Next: [Saving things](07-saving.md)
