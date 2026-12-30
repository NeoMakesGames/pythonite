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
homepage = "https://github.com/ana/magic-wands"
```

- The `id` can't change later. Worlds remember your items by it.
- Save a square picture as `icon.png` next to `pythonite.toml`.
- Raise the `version` each time you share a new one.

## The jar

```
pythonite build
```

The result is `build/magic_wands-1.0.0.jar`. It is a normal Fabric mod: the people who use it don't need Pythonite, and they don't need Python either unless you used `@python`. They need, for the same Minecraft version:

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

Change these lines in `pythonite.toml` (add them if they are not there), build, and fix what the errors point at:

```toml
minecraft = "26.3"
loader = "0.20.1"
fabric_api = "0.167.0+26.3"
```

Minecraft changes its classes between versions, so expect some work, above all in mixins. Pythonite itself is tested with the versions above. If its own helpers don't fit a newer game yet, it says so instead of making a broken jar.

## Where to go from here

- The [cookbook](../cookbook.md) has short answers to "how do I...?"
- The [advanced examples](../advanced.md) build a container, a renderer and a projectile from the game's own classes.
- The [reference](../reference.md) lists every option.
- [Coming from Java](../from-java.md) helps you use tutorials written for Java.
