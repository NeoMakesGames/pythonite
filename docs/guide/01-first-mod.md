# 1. Your first mod

By the end of this page you will have Minecraft open with a wand you made that throws lightning.

You need to know a little Python: variables, functions and `if`. You don't need to know Java, and you don't need to install it.

## Install

You need Python 3.11 or newer. In a terminal:

```
pip install pythonite
pythonite template "Magic Wands"
cd magic_wands
pythonite run
```

If you got Pythonite as a file, use its name instead: `pip install pythonite-0.7.0-py3-none-any.whl`.

`pythonite template` makes a mod that already does something, so you have code to play with. When you want to start from nothing, use `pythonite new "My Mod"`. To see all the ready-made ones, use `pythonite template` alone.

Both ask which Minecraft versions the mod is for. Move with the arrows, tick with the space bar, and press enter:

```
Which Minecraft versions is it for?
  arrows: move   space: tick   a: all   enter: done

> [x] 26.4  26.4 and 26.4.1
  [ ] 26.3
  [ ] 26.2
  [ ] 26.1  26.1, 26.1.1 and 26.1.2
```

One is easiest while you learn. You can [add more later](14-sharing.md#several-minecraft-versions).

The first `run` downloads Minecraft, Fabric and, if you don't have it, Java 25, so it takes a few minutes. After that, a build takes a few seconds. The game opens with a test player called Dev, and your normal Minecraft is not touched.

Create a world in **Creative** mode. Press `E`, go to the last page of tabs, and you will find the Magic Wands tab. Take the lightning wand, look at the ground and right-click.

![A player holding a wand while lightning strikes](../images/wand.png)

## What is in the folder

| | |
|---|---|
| `src/main.py` | your code |
| `pythonite.toml` | the name, version and settings of your mod |
| `textures/` | your pictures (`.png`) |
| `sounds/` | your sounds (`.ogg`) |
| `typings/` | made by Pythonite, so your editor can complete names. It is a link to a folder that all your mods share |
| `pyproject.toml`, `.vscode/`, `.idea/`, `.jedi/` | settings that tell editors about `typings/` |
| `run/` | the test game: its worlds and settings |
| `build/` | the finished jar |

## Reading the code

Open `src/main.py`. This is the first wand:

```python
from pythonite import *

mod = Mod()


@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player: Player):
    """Right-click to strike whatever you are looking at."""
    target = player.looking_at(50)
    if target:
        player.world.strike_lightning(target)
```

- `mod = Mod()` is your mod. Everything you add to the game starts with `mod.`
- `@mod.item()` above a function makes a new item. The function runs when a player right-clicks with it.
- The function's name becomes the item's id, `magic_wands:lightning_wand`, and its name in the game, "Lightning Wand".
- `player: Player` is the player who clicked. The part after the colon is a *type hint*. Pythonite would know it anyway, but your editor needs it to list what a player can do. You choose which things you want to receive: a function with `player, world, stack` gets the world and the item stack too.
- `player.looking_at(50)` gives the position of the block the player looks at, up to 50 blocks away, or `None` if that is only sky. That is why there is an `if`.

## Change something

Leave the game open, change the code and save the file. Make the wand explode things too:

<!-- alone -->
```python
@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player: Player, world: World):
    target = player.looking_at(50)
    if target:
        world.strike_lightning(target)
        world.explosion(target, power=3)
        player.tell("&eBoom!")
```

A moment later the chat says `Reloaded lightning_wand`, and the next right-click explodes. See [what reloads](#what-reloads-while-the-game-runs).

`&e` in a text makes it yellow. The codes are the usual ones of Minecraft: `&c` red, `&a` green, `&b` aqua, `&l` bold, `&r` back to normal.

## What reloads while the game runs

`pythonite run` watches the mod's folder. When you save, it builds again and puts what changed into the game, and says so in the terminal and the chat:

| You change | What happens |
|---|---|
| the code inside a function or a method, and new functions that are not for `mod` | works at once. Variables keep their values |
| textures, models, sounds, names, recipes, loot tables, tags, advancements | works at once. The game may blink while it loads pictures again |
| biomes, dimensions, enchantments, villager trades | leave the world and join it again |
| anything that happens once, as the game starts | restart: type `r` and press Enter in the terminal |

What happens once is everything outside functions: a new item, block, creature or command, the numbers in a `@mod.` line such as `cooldown=0.5`, the parameters of a command, a new variable. So does a new method in a class, and a change to a `@python` function or a mixin. Pythonite says which it was, and the game keeps running the old code until you restart.

The terminal shows only what is about your mod: what it prints, its errors and warnings, and crashes. Minecraft's own log is in `run/logs/latest.log`, and `pythonite run --log` shows all of it in the terminal.

Something that already started, such as a function that is waiting at `await`, finishes with the old code.

## If you make a mistake

Write `player.tel("Boom!")` and build. Pythonite checks your code before the game starts:

```
src/main.py:11: error: Player has no `tel`
  11 |         player.tel("Boom!")
     |         ^^^^^^^^^^
  hint: did you mean `tell`?
```

Fix the line the arrow points at and save again. While the game runs, the mistake is also said in the chat, and the game keeps the code it had.

## Your editor

Open the mod's folder (not just the file) in your editor. After the first build, it completes the names of Pythonite, Minecraft and Fabric, and shows what they do. In **VS Code** you only need the Python extension. **PyCharm** and editors that use Pyright, Pylance, Jedi, ty, Pyrefly or Zuban find their settings in the folder.

Point at a name to read what it is for. Most methods have a description, and many say what each parameter is:

```
add_goal(prio: int, goal: Goal)

Adds something for this creature to do.

Args:
    prio: How important it is. Lower numbers win: a goal with 1 stops one with 5
          if both need the same part of the body.
    goal: what to do, such as FloatGoal(self)

self.goal_selector.add_goal(2, MeleeAttackGoal(self, 1.0, True))
```

[Chapter 10](10-minecraft-classes.md#descriptions) tells where these texts come from.

For parameters, an editor can only help if the type is written: `player: Player`. You can leave it out and let Pythonite add it:

```
$ pythonite hints
src/main.py: added 3
```

This changes only the lines that define functions. It is safe to use as often as you like.

In VS Code there is more:

- Type `moditem`, `modblock`, `modcommand`, `modkey` or `modtest` to insert a whole function. `mod` lists them all.
- `Ctrl+Shift+B` builds, and shows mistakes in the *Problems* list, where a click takes you to the line.
- *Terminal > Run Task* has "run Minecraft", "test" and "add type hints".

Many editors also complete ids inside quotes, such as `player.give("dia...")`. If yours doesn't, `Items.DIAMOND` works in all of them.

If names stop completing, use `pythonite editor` to set it up again.

## Disk space

What all mods need (Minecraft, its textures and sounds, Fabric, the type files, Python packages) is kept once for all of them. To see where, or to move it to another drive:

```
pythonite config
pythonite config cache_location D:\pythonite
```

Next: [Items](02-items.md)
