# Pythonite

Write Minecraft mods in Python. They come out as normal, fast Fabric mods.

```python
from pythonite import *

mod = Mod()


@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player: Player):
    target = player.looking_at(50)
    if target:
        player.world.strike_lightning(target)


@mod.command
def heal(player: Player):
    player.health = player.max_health
    return "Good as new"
```

![A player using the lightning wand](docs/images/wand.png)

That is a whole mod: a wand with its name, picture and cooldown, and a `/heal` command.

- **Easy things are short.** Items, blocks, liquids, tools, armor, creatures, effects, potions, commands, recipes, advancements, enchantments, ores, HUDs, keys, screens and saved data take a few lines each.
- **Nothing is out of reach.** The objects you get are Minecraft's own, and every class of the game, the Fabric API and other mods can be imported, extended and changed, with mixins if needed.
- **It is a real Fabric mod.** Your Python is compiled, so there is no Python in the game to slow it down. Players need Fabric Loader, the Fabric API and your jar, nothing else.
- **Python packages work too.** Functions marked `@python` run in real Python next to the game, with NumPy or anything from PyPI.
- **Your editor helps.** It completes all of Minecraft and tells you what methods and their parameters are for, in VS Code, PyCharm and any editor with a Python language server.
- **No restarting for every change.** Save a file and `pythonite run` puts the new code, textures and recipes into the game that is open.
- **Mistakes are found early.** Wrong names, types, item ids, and client code used on the server are errors when you build, with the line and a hint.

## Start

You need Python 3.11 or newer. Java, Minecraft and Fabric are downloaded for you.

```
pip install pythonite
pythonite template "Magic Wands"
cd magic_wands
pythonite run
```

## Learn

- **[The guide](docs/guide/01-first-mod.md)** goes from the first item to mixins, in 14 short chapters:
  [first mod](docs/guide/01-first-mod.md),
  [items](docs/guide/02-items.md),
  [blocks](docs/guide/03-blocks.md),
  [recipes](docs/guide/04-recipes.md),
  [events and commands](docs/guide/05-events-commands.md),
  [time](docs/guide/06-time.md),
  [saving](docs/guide/07-saving.md),
  [creatures](docs/guide/08-creatures.md),
  [the screen](docs/guide/09-screen.md),
  [Minecraft's classes](docs/guide/10-minecraft-classes.md),
  [mixins](docs/guide/11-mixins.md),
  [Python packages](docs/guide/12-python-packages.md),
  [testing](docs/guide/13-testing.md),
  [sharing](docs/guide/14-sharing.md).
- **[The cookbook](docs/cookbook.md)** answers "how do I...?" with code to copy.
- **[Advanced examples](docs/advanced.md)**: a container with its own screen, a block that draws, a projectile.
- **[The reference](docs/reference.md)** lists every option, event and helper, and what of Python works.
- **[Coming from Java](docs/from-java.md)** is for following Java tutorials.

## Versions

Minecraft 26.1, 26.2, 26.3 and 26.4, with Fabric. One mod can be for several of them: `minecraft = ["26.3", "26.4"]` in `pythonite.toml` makes one jar for each. See [several Minecraft versions](docs/guide/14-sharing.md#several-minecraft-versions).

Newer versions are looked up and tried. Versions before 26.1 don't work.

## Working on Pythonite

```
pip install -e . pytest
pytest                  # compiles every example in the docs and runs the tests inside Minecraft, in every version
                        # only some versions: PYTHONITE_TEST_MC="26.3 26.4.1" pytest
python tools/make_reference.py
```

`src/pythonite` has the compiler (`exprs.py`, `stmts.py`, `program.py`), what `mod.` can do (`decls.py`), the helpers that go into each mod (`runtime/`, in Java), and the command line (`cli.py`).

The descriptions in `src/pythonite/notes` are Pythonite's own (`easy.txt`, `minecraft.txt`), or come from [Fabric API](https://github.com/FabricMC/fabric) (`fabric.txt`, Apache License 2.0) and [Parchment](https://parchmentmc.org) (`parchment.txt`, CC0). `tools/make_notes.py` makes the last two.

Not affiliated with Mojang, Microsoft or Fabric. MIT license.
