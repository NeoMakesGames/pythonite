# 1. Your first mod

By the end of this page you will have Minecraft open with a wand you made that throws lightning.

You need to know a little Python: variables, functions and `if`. You don't need to know Java, and you don't need to install it.

## Install

You need Python 3.11 or newer. In a terminal:

```
pip install pythonite
pythonite new "Magic Wands"
cd magic_wands
pythonite run
```

If you got Pythonite as a file, use its name instead: `pip install pythonite-0.1.1-py3-none-any.whl`.

The first `run` downloads Minecraft, Fabric and Java into a folder called `.pythonite` in your home folder, so it takes a few minutes. After that, a build takes a few seconds. The game opens with a test player called Dev, and your normal Minecraft is not touched.

Create a world in **Creative** mode. Press `E`, go to the last page of tabs, and you will find a tab with your mod's name. Take the lightning wand, look at the ground and right-click.

![A player holding a wand while lightning strikes](../images/wand.png)

## What is in the folder

| | |
|---|---|
| `src/main.py` | your code |
| `pythonite.toml` | the name, version and settings of your mod |
| `textures/` | your pictures (`.png`) |
| `sounds/` | your sounds (`.ogg`) |
| `typings/` | made by Pythonite, so your editor can complete names |
| `run/` | the test game: its worlds and settings |
| `build/` | the finished jar |

## Reading the code

Open `src/main.py`. This is the important part:

```python
from pythonite import *

mod = Mod()


@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player):
    """Right-click to strike whatever you are looking at."""
    target = player.looking_at(50)
    if target:
        player.world.strike_lightning(target)
```

- `mod = Mod()` is your mod. Everything you add to the game starts with `mod.`
- `@mod.item()` above a function makes a new item. The function runs when a player right-clicks with it.
- The function's name becomes the item's id, `magic_wands:lightning_wand`, and its name in the game, "Lightning Wand".
- `player` is the player who clicked. You choose which things you want to receive: a function with `player, world, stack` gets the world and the item stack too.
- `player.looking_at(50)` gives the position of the block the player looks at, up to 50 blocks away, or `None` if that is only sky. That is why there is an `if`.

## Change something

Close the game, change the code, and use `pythonite run` again. Make the wand explode things too:

<!-- alone -->
```python
@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player, world):
    target = player.looking_at(50)
    if target:
        world.strike_lightning(target)
        world.explosion(target, power=3)
        player.tell("&eBoom!")
```

`&e` in a text makes it yellow. The codes are the usual ones of Minecraft: `&c` red, `&a` green, `&b` aqua, `&l` bold, `&r` back to normal.

## If you make a mistake

Write `player.tel("Boom!")` and build. Pythonite checks your code before the game starts:

```
src/main.py:11: error: Player has no `tel`
  11 |         player.tel("Boom!")
     |         ^^^^^^^^^^
  hint: did you mean `tell`?
```

Fix the line the arrow points at and try again.

## Set up your editor

In **VS Code**, install the Python extension and open your mod's folder. That is all: completion works because of the `typings/` folder. In **PyCharm**, right-click `typings` and choose *Mark Directory as > Sources Root*.

An editor can't know what `player` is in `def lightning_wand(player)`. Pythonite does know, so the code works, but if you want the editor to list everything a player can do, say it:

<!-- alone -->
```python
@mod.item()
def jump_stick(player: Player, world: ServerWorld):
    player.launch(0, 1, 0)
```

Type hints like `player: Player` are optional almost everywhere. The [reference](../reference.md#python-in-pythonite) says where they are needed.

Next: [Items](02-items.md)
