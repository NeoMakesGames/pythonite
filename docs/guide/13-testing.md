# 13. Testing and fixing

## Tests that run in the game

A test is a function that checks something with `assert`. `pythonite test` starts a small Minecraft server without a window, runs them all in a few seconds, and says which ones failed:

```python
from pythonite import *

mod = Mod()

RUBY = mod.item()
RUBY_ORE = mod.block(drops=RUBY)


@mod.effect(every=0.1)
def bleeding(entity: LivingEntity, level: int):
    entity.damage(level)


@mod.test
def ore_can_be_placed(test: Test):
    pos = test.at(1, 1, 1)
    test.world.set_block(pos, RUBY_ORE)
    assert test.world.get_block(pos) == RUBY_ORE


@mod.test
def giving_and_taking(test: Test):
    player = test_player(test)
    player.give(RUBY, 5)
    assert player.take(RUBY, 2)
    assert player.count_item(RUBY) == 3, "two rubies should be gone"


@mod.test(seconds=10)
async def bleeding_hurts(test: Test):
    cow = test.world.spawn("cow", test.at(2, 1, 2))
    before = cow.health
    cow.add_effect(bleeding, 2)
    await sleep(1)
    assert cow.health < before
```

```
$ pythonite test
Running 3 tests in Minecraft
  ok   ore_can_be_placed
  ok   giving_and_taking
  ok   bleeding_hurts
All 3 tests passed
```

Each test gets its own empty space. `test.at(x, y, z)` turns a place inside it into a real position. `test_player(test)` makes a player there, and `test.use_item(player, WAND)` makes them right-click with an item. The game runs as fast as it can during tests, so `await sleep(10)` there takes much less than ten seconds. Tests are left out of the jar that you share.

## Looking around while it runs

`print()` writes to the log, and you see it in the terminal during `pythonite run`. It is still the fastest way to find out what your code is doing.

Start the game, press `F3` for information about where you are, and use `/give`, `/summon` and `/effect` to try things quickly.

## Errors while building

Pythonite reports all the mistakes that it finds, with the line and usually a hint. Some that surprise people:

| The error | Why |
|---|---|
| ``parameter `x` needs a type hint`` | Nothing tells what `x` is. Write `x: int` or `x: Player`. |
| ``Entity has no `health` `` | Not every entity has health: think of a boat. Check with `if isinstance(target, LivingEntity):` first. |
| ```SCORES` needs a type hint`` | An empty list or dict doesn't say what goes in it. Write `SCORES: dict[str, int] = {}`. |
| `... runs on the client` | Something for the screen was used on the server. See [chapter 9](09-screen.md). |

## Errors while playing

If your code fails, the log shows the line of your Python file:

```
java.lang.NullPointerException: ...
    at pythonite.mods.magic_wands.main.Common.lightning_wand(main.py:14)
```

A `NullPointerException` means that something was `None` and you used it as if it wasn't, like `AttributeError: 'NoneType' object has no attribute` in Python. Look at line 14 and check for `None` first.

An error in an item, a command or a timer is written in the log and the game goes on. An error in a mixin or in a creature's `tick` can crash the game, and then the report is in `run/crash-reports`.

## Seeing the Java

`pythonite java` lists the Java files made from your code. You never need them, but they are readable, and it is a good way to learn how things look on the other side.

Next: [Sharing your mod](14-sharing.md)
