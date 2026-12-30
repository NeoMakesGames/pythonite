# 14. Sharing your mod

## Before you share it

Fill in `pythonite.toml`:

```toml
id = "magic_wands"
name = "Magic Wands"
version = "1.0.0"
description = "Wands that throw lightning, fire and pigs"
authors = ["Ana"]
license = "MIT"
minecraft = "26.4"
homepage = "https://github.com/ana/magic-wands"
```

- The `id` can't change later. Worlds remember your items by it.
- Save a square picture as `icon.png` next to `pythonite.toml`.
- Raise the `version` each time you share a new one.

## The jar

```
pythonite build
```

The result is `build/magic_wands-1.0.0.jar` (or [one for each version](#several-minecraft-versions)). It is a normal Fabric mod: the people who use it don't need Pythonite, and they don't need Python either unless you used `@python`. They need, for the same Minecraft version:

1. [Fabric Loader](https://fabricmc.net/use)
2. [Fabric API](https://modrinth.com/mod/fabric-api), in the `mods` folder
3. your jar, in the `mods` folder

`pythonite install` copies it to your own Minecraft, so you can play with it. For a launcher that keeps its own folders, such as Prism, use `pythonite install --to "path of the instance"`.

## Publishing

[Modrinth](https://modrinth.com) and [CurseForge](https://www.curseforge.com/minecraft) are where most people look for mods. Create a project, upload the jar, choose **Fabric** and your Minecraft version, and mark **Fabric API** as required. A few screenshots help more than a long text.

If your mod has creatures, blocks or items, it is needed on the server *and* on every player's computer. If it only draws on the screen, players can use it alone.

## Servers

The same jar goes into the `mods` folder of a Fabric server. If it uses `@python`, install Python there.

## Other languages

Put translations in `resources/assets/<your mod>/lang/`, for example `es_ar.json`:

```json
{
  "item.magic_wands.lightning_wand": "Varita de rayos"
}
```

The keys are in `lang/en_us.json` inside your jar, which is a zip file.

## New Minecraft versions

Change this line in `pythonite.toml` (add it if it is not there):

```toml
minecraft = "26.4"
```

Then build, and fix what the errors point at. Pythonite finds the Fabric that goes with it.

What you make with `mod.item`, `mod.block`, `mod.entity`, `mod.on` and the other easy parts normally works as it is, because Pythonite knows the differences. Minecraft's own classes do change between versions, so expect some work where you import from `net.minecraft`, above all in mixins.

This Pythonite is tested with Minecraft 26.1.2, 26.2, 26.3 and 26.4.1. Newer ones are looked up and tried. If Pythonite's own helpers don't fit one yet, it says so instead of making a broken jar. Versions before 26.1 don't work.

## Several Minecraft versions

One mod can be for many versions at once. `pythonite new` lets you tick them, and later you can change the list:

```toml
minecraft = ["26.1", "26.3", "26.4"]
```

| Command | |
|---|---|
| `pythonite build` | makes one jar for each: `magic_wands-1.0.0+26.1.jar`, `magic_wands-1.0.0+26.3.jar`, ... |
| `pythonite test` | runs your tests in each |
| `pythonite run` | opens the newest. `pythonite run --mc 26.1` opens another |

### Small updates share a jar

`"26.1"` means 26.1, 26.1.1 and 26.1.2, and `"26.4"` means 26.4 and 26.4.1. The jar is made with the newest of them. Then Pythonite looks at everything your mod uses from Minecraft and checks that the older ones have it too, that the methods you replace are the same, and that the methods your mixins change do exactly the same. The result is shown, and the jar says it to Minecraft:

```
Built build/magic_wands-1.0.0+26.4.jar in 3.1 s
  works in Minecraft 26.4, 26.4.1
```

If an older one doesn't fit, the jar is only for the ones that do, and you see why. For a jar of its own, name it: `"26.4.0"` is only 26.4, and `"26.4.1"` is only 26.4.1.

The check compares code. It can't see that the game *behaves* differently, for example because Mojang fixed a bug, so try your mod in the versions that matter to you.

### Different code for a version

If something is wrong in only one version, the error says so:

```
src/main.py:9: error: PoseStack has no `rotate_degrees` (only on Minecraft 26.1)
```

Where the versions need different code, ask for the version:

```python
if MINECRAFT >= "26.4":
    from net.minecraft.world.level.block.sounds import BlockSoundSets
else:
    from net.minecraft.world.level.block import SoundType


@mod.command
def wood_sound():
    if MINECRAFT >= "26.4":
        return str(BlockSoundSets.WOOD)
    return str(SoundType.WOOD)
```

This is decided while building. Each jar gets only its own part, so it does not matter that `SoundType` doesn't exist in 26.4. You can use it around imports, functions, classes, methods inside a class, and normal lines.

- `<`, `<=`, `>`, `>=`, `==`, `!=` and `in ("26.2", "26.3")` work, also with `and`, `or` and `not`.
- `MINECRAFT == "26.4"` is true in all of 26.4, also in 26.4.1.
- Each version has its own worlds in `run/`, because an older Minecraft can't open a world of a newer one.

### In your editor

The type files have the names of all your versions together, and what is not the same everywhere says so when you point at it:

- "Only in Minecraft 26.3 and 26.4."
- "Only in Minecraft 26.1 and 26.3. In 26.4 it is in net.minecraft.client.renderer.pipeline."
- "Differs: 26.1 and 26.3 (gui, mouse_x, mouse_y, a); 26.4 (gui)."

Ids in quotes, such as `"poplar_log"`, are offered from all versions without a note, because editors can't show one there. The build tells you if a version doesn't have one. `pythonite show Screen --mc 26.1` and `pythonite find sound --mc 26.1` look into one version.

### Jars of other mods

They are usually for one version, so give each its own:

```toml
[libraries]
all = ["libs/some-java-library.jar"]
"26.3" = ["libs/other-mod-for-26.3.jar"]
"26.4" = ["libs/other-mod-for-26.4.jar"]
```

When you publish, upload every jar and choose the Minecraft versions that `pythonite build` showed for it.

## Where to go from here

- The [cookbook](../cookbook.md) has short answers to "how do I...?"
- The [advanced examples](../advanced.md) build a container, a renderer and a projectile from the game's own classes.
- The [reference](../reference.md) lists every option.
- [Coming from Java](../from-java.md) helps you use tutorials written for Java.
