# Reference

- [Commands](#commands) · [pythonite.toml](#pythonitetoml)
- [Content: `mod.item`](#moditem), [tools and armor](#tools-and-armor), [`mod.block`](#modblock), [slabs, stairs and doors](#slabs-stairs-fences-walls-doors), [`mod.entity`](#modentity), [`mod.effect`](#modeffect), [`mod.potion`](#modpotion), [`mod.enchantment`](#modenchantment), [recipes, loot, trades, tags](#recipes-loot-trades-and-tags), [sounds, tabs, ids](#sounds-tabs-and-ids)
- [Behaviour: handlers](#handlers), [events](#events), [`mod.every`](#timers), [`mod.command`](#modcommand), [`mod.data`](#moddata), [`mod.container`](#modcontainer), [block entities](#block-entities), [`mod.config`](#modconfig)
- [The client: HUD, keys, screens, calls](#the-client)
- [Helpers on Minecraft's classes](#helpers), [functions](#functions), [conversions](#conversions)
- [Mixins](#mixins) · [`@python`](#python) · [`mod.test`](#modtest)
- [Python in Pythonite](#python-in-pythonite), what works and what doesn't

## Commands

| | |
|---|---|
| `pythonite new NAME` | makes an empty mod. It asks for the Minecraft versions; `--mc 26.1,26.4` answers beforehand |
| `pythonite template [WHICH] [NAME]` | makes a mod from a ready-made one: "Magic Wands", "Gem Tools", "Creatures", "Spell Book", "Meteor Wand", "Rune Forge", "Enchanted Gear" or "Crystal Boss". Alone, lists them in groups |
| `pythonite run` | builds it, starts Minecraft with it and [reloads what you change](guide/01-first-mod.md#what-reloads-while-the-game-runs) (`--name Alex` changes the player's name, `--log` shows all of Minecraft's log) |
| `pythonite build` | makes the jar in `build/`, or one for each Minecraft version |
| `pythonite test` | runs the `@mod.test` functions in the game |
| `pythonite install` | copies the jar to your Minecraft's `mods` folder (`--to FOLDER` for another one) |
| `pythonite download [VERSIONS]` | puts Minecraft versions in the cache ahead of time |
| `pythonite show CLASS [WORD]` | lists what a class has and what it is for. `pythonite show Mob.set_target` explains one method |
| `pythonite find WORD` | searches classes and ids |
| `pythonite java` | lists the Java made from your code |
| `pythonite hints` | adds the type hints that are known to your code, so editors can complete it |
| `pythonite editor` | sets up `typings/` and missing editor settings again |
| `pythonite config [SETTING] [VALUE]` | shows or changes the settings of this computer |
| `pythonite doctor` | shows versions and folders, and checks that everything is there |

`run`, `build`, `test`, `install`, `show`, `find` and `java` accept `--mc 26.3`, to use only that Minecraft version. See [several Minecraft versions](guide/14-sharing.md#several-minecraft-versions).

Other mods that you want in the test game go in `run/mods`, or `run/26.3/mods` if your mod has several versions.

**The cache.** Downloads, the game's textures and sounds, type files and Python packages are shared by all your mods. Normally they are in `%LOCALAPPDATA%\pythonite\cache` on Windows, `~/Library/Caches/pythonite` on macOS and `~/.cache/pythonite` on Linux. `pythonite config cache_location D:\pythonite` moves them, and `pythonite config cache_location default` moves them back. You can delete the folder; what is needed is downloaded again.

Environment variables: `PYTHONITE_HOME` is a cache folder that wins over the setting, `PYTHONITE_JAVA` is a JDK to use, and `PYTHONITE_PYTHON` is the Python that `@python` functions use.

## pythonite.toml

| | |
|---|---|
| `id` | small letters, numbers and `_`. Don't change it after people have worlds with your mod |
| `name`, `version`, `description` | shown in the game |
| `authors` | a list |
| `license`, `homepage` | |
| `requirements` | Python packages for `@python` functions |
| `libraries` | jars of Java libraries or other mods. As a table, [different ones for each version](guide/14-sharing.md#several-minecraft-versions) |
| `depends` | a table of mods that must be there: `depends = { sodium = ">=0.7" }` |
| `minecraft` | the version, `"26.4"`, or [several](guide/14-sharing.md#several-minecraft-versions), `["26.3", "26.4"]`. `"26.4"` is for 26.4 and 26.4.1, `"26.4.1"` and `"26.4.0"` are for only one. If the line is not there, 26.3 |
| `loader`, `fabric_api` | only if you want others than the ones Pythonite chooses. For several versions `fabric_api` can be a list |

Folders, all optional except `src/`: `src/` (with `main.py`; other files can be imported), `textures/`, `models/` (item and block models, for example from Blockbench: `models/ruby.json` is used for `ruby`), `sounds/`, `resources/` (copied into the jar), `python/` (files for `@python` functions), `java/`. `icon.png` is the mod's icon.

## mod.item

`RUBY = mod.item()` or `mod.item("ruby")`; above a function, `@mod.item()`; above a class that extends `Item`, `@mod.item()`.

| Option | |
|---|---|
| `name` | what players see. Made from the id if you leave it out |
| `texture` | file name in `textures/`, normally the id; or a game texture, `"minecraft:item/stick"` |
| `model` | the id of a model of yours in `resources/`, instead of the flat picture |
| `color` | colour of the stand-in picture |
| `max_count` | 1 to 99, normally 64 |
| `food` | a number, or `Food(nutrition, saturation, always_edible=False)` |
| `durability` | number of uses |
| `rarity` | `"common"`, `"uncommon"`, `"rare"` or `"epic"` |
| `fireproof` | doesn't burn in lava |
| `enchantability` | |
| `glint`, `cooldown`, `tooltip` | the enchanted shine, seconds between uses, text or list of texts |
| `tags` | game tags to join: `["beacon_payment_items"]` |
| `tab` | the id of one of your tabs, or a game tab such as `"minecraft:combat"` |

`mod.food("pie", food=8)` is the same with `food` set.

## Tools and armor

`mod.sword`, `mod.pickaxe`, `mod.axe`, `mod.shovel` and `mod.hoe` take the options of `mod.item`, and `material`, `damage` and `speed` (attack speed). `material` is a game one (`"wood"`, `"stone"`, `"copper"`, `"iron"`, `"gold"`, `"diamond"`, `"netherite"`) or yours:

`mod.tool_material(id, durability=1000, speed=8, damage=3, enchantability=12, mines_like="diamond", repair=RUBY)`

`mod.armor(id, defense=[3, 8, 6, 3], durability=33, toughness=0, knockback_resistance=0, enchantability=10, repair=RUBY, name=..., color=..., tab=...)` returns the helmet, chestplate, leggings and boots.

## mod.block

`mod.block()`, `@mod.block()` above a function (right-click), or above a class that extends `Block`.

| Option | |
|---|---|
| `name`, `color`, `model`, `tags`, `tab` | as for items |
| `texture` | a name, or `{"side": ..., "top": ..., "bottom": ...}` |
| `hardness`, `resistance` | time to break (1.5 is stone, -1 can't be broken); strength against explosions |
| `tool` | `"pickaxe"`, `"axe"`, `"shovel"` or `"hoe"` mines it fast |
| `level` | `"stone"`, `"iron"` or `"diamond"`: the weakest tool that gets the drop |
| `needs_tool` | drops nothing without the right tool. On when `level` is set |
| `light` | 0 to 15 |
| `sound` | <!-- SOUNDS -->`"stone"`, `"wood"`, `"grass"`, `"gravel"`, `"metal"`, `"glass"`, `"wool"`, `"sand"`, `"snow"`, `"slime"`, `"amethyst"`, `"deepslate"`, `"netherite"`<!-- /SOUNDS --> |
| `transparent` | for pictures with see-through parts |
| `solid` | `False` lets things walk through |
| `drops`, `drop_count` | another item, or `None` for nothing |
| `entity` | a `BlockEntity` class of yours |

`mod.ore(block, size=8, per_chunk=8, y=(-64, 32), where="overworld")` generates it underground; `where` can be `"nether"` or `"end"`.

## Slabs, stairs, fences, walls, doors

`mod.slab(of)`, `mod.stairs(of)`, `mod.fence(of)`, `mod.wall(of)` and `mod.door(of)` make a block that matches `of`, one of yours or a full block of the game. `mod.block_set(of)` makes all five and gives them in that order. [The guide](guide/03-blocks.md#slabs-stairs-fences-walls-and-doors)

| Option | |
|---|---|
| `id` | by default the block's name and the kind: `ruby_block` gives `ruby_slab`. For `block_set`, the first part of the five ids |
| `name` | the name in the game. For `block_set`, the first part of the five names |
| `texture` | as in `mod.block`; by default the block's picture |
| `recipe=True` | a crafting recipe, and a stonecutter recipe if the block is mined with a pickaxe |
| `tab="main"` | creative tab |
| `needs_redstone=False` | only for `mod.door`: it can't be opened by hand |

## mod.liquid

`ACID = mod.liquid("acid", color=0x60E020)` is a liquid of your own, with a bucket, `ACID.bucket`. It is placed like a block: `world.set_block(pos, ACID)`. Needs Minecraft 26.1.2 or newer.

| Option | |
|---|---|
| `like` | `"water"` (runs fast; you swim and drown in it; puts out fire) or `"lava"` (thick, glows, burns and hurts) |
| `name`, `color`, `tab`, `tags` | as for blocks; `tags` are fluid tags |
| `damage` | taken twice a second; 2 is one heart. 0, or 4 like lava |
| `fire` | seconds that things burn. 0, or 15 like lava |
| `light` | 0 to 15. 0, or 12 like lava |
| `spread` | blocks it flows, 1 to 7. 7, or 3 like lava |
| `flow_time` | seconds to flow one block. 0.25, or 1.5 like lava |
| `infinite` | `True`: two still blocks beside each other make a third |
| `cools_into` | the block a still one becomes when water touches it |
| `death` | what follows the player's name when it kills |
| `texture` | `textures/block/<texture>.png` and `<texture>_flow.png`; frames below each other, as the game's water has them |

<!-- LIQUID_HANDLERS -->
| | Values |
|---|---|
| `on_touch` | `entity`, `world`, `pos`, `state` |
<!-- /LIQUID_HANDLERS -->

## mod.entity

Goes above a class that extends a creature (`Monster`, `Zombie`, `Animal`, `Pig`, `PathfinderMob`...). Above one that extends `Entity` itself it makes [something that is not alive](guide/08-creatures.md#things-that-are-not-alive), with `def draw(self, pen)`; then only `id`, `name`, `size`, `category` and `save` can be used.

| Option | |
|---|---|
| `health`, `speed`, `damage`, `armor`, `follow_range`, `knockback_resistance` | what you leave out comes from the parent |
| `size` | width and height, `(0.6, 1.8)` |
| `save` | `False`: it is gone when the world is loaded again |
| `name`, `texture`, `fireproof` | |
| `spawns_in`, `spawn_weight`, `group` | `"overworld"`, `"nether"` or `"end"`; how common (20); how many together (`(1, 3)`) |
| `boss_bar` | a health bar at the top of the screen for players nearby, in `"pink"`, `"blue"`, `"red"`, `"green"`, `"yellow"`, `"purple"` or `"white"`. A boss never despawns |
| `goals` | ready-made [goals](guide/08-creatures.md#deciding-what-it-does): `"swim"`, `"flee_players"`, `"melee"`, `"wander"`, `"watch_players"`, `"look_around"`, `"fight_back"`, `"target_players"` |
| `spawn_egg`, `color`, `tab` | an egg is made unless `spawn_egg=False` |
| `category` | `"monster"`, `"creature"`, `"ambient"`, `"water_creature"` or `"misc"` |

It is drawn like its parent. For another model or renderer, write the renderer class and register it with `entity_renderer(TYPE, RendererClass)`.

`@mod.goal(priority=2, when=None, cooldown=0, moves=True, mobs=[])` above `def f(mob)` makes [a goal of your own](guide/08-creatures.md#goals-of-your-own). `f(self, ...)` makes the goal for `goal_selector.add_goal`. Or put `f` in `goals=`, or call `f.give(mob)` and `f.take(mob)`. It can also go on a method `def f(self)` of one creature, without `mobs`.

## mod.effect

`@mod.effect(name=..., kind="neutral", color=0xAA0000, every=1)` above `def f(entity, level)`. `kind` is `"beneficial"`, `"harmful"` or `"neutral"`, and `every` is in seconds. The function can receive `entity`, `world` and `level`.

## mod.potion

`NAME = mod.potion(effect, reagent="emerald")` is a potion of one of your own effects, or of one of the game's such as `"glowing"`. It is brewed in a brewing stand from an awkward potion and the reagent, and comes as a bottle, a splash potion, a lingering potion and a tipped arrow.

| Option | Meaning |
|---|---|
| `reagent` | what goes in the top of the brewing stand: an item of the game or your own |
| `base` | the potion below it: `"awkward"` (the default), `"water"` or a potion of your own |
| `seconds`, `level` | how long the effect lasts (180) and how strong it is (1) |
| `longer`, `stronger` | redstone makes it last 8/3 as long, glowstone dust makes it one level stronger for half as long; `False` turns one off |
| `id`, `name` | its id, and what comes after "Potion of" |

| | |
|---|---|
| `NAME.bottle()`, `NAME.splash()`, `NAME.lingering()`, `NAME.arrow()` | a stack of it |
| `NAME.longer`, `NAME.stronger` | what redstone and glowstone dust make of it, with the same four |
| `NAME.holder()`, `NAME.id` | the potion as the game knows it, and its id |

## mod.enchantment

`@mod.enchantment(on="sword")` above a function that runs on every hit, or `NAME = mod.enchantment(on="sword")` without one.

| | |
|---|---|
| `on` | what it can go on: `"sword"`, `"axe"`, `"pickaxe"`, `"shovel"`, `"hoe"`, `"spear"`, `"melee"`, `"tool"`, `"bow"`, `"crossbow"`, `"trident"`, `"mace"`, `"fishing_rod"`, `"armor"`, `"helmet"`, `"chestplate"`, `"leggings"`, `"boots"`, `"anything"`, an item, a `"#tag"`, or a list of these |
| `name`, `max_level=1` | |
| `weight=5` | how often it comes up: Sharpness has 10, Mending 2 |
| `treasure`, `curse` | not in the enchanting table, only in loot and from librarians; a curse is also red and can't be removed with a grindstone |
| `excludes` | enchantments it can't be together with: `["sharpness"]`, or your own |
| `damage`, `protection` | per level: extra damage with it (Sharpness has about 0.5), or less damage taken (each point is 4%) |
| `attributes` | per level: `{"max_health": 4, "movement_speed": 0.02}` |
| `every=1` | seconds between two calls of `on_tick` |
| `slot` | where it has to be to work, if `on` doesn't say it: `"mainhand"`, `"offhand"`, `"hand"`, `"head"`, `"chest"`, `"legs"`, `"feet"`, `"armor"` or `"any"` |

An item of your own can only be enchanted in the table if it has an `enchantability`. Swords, tools and armor from `mod.` have one.

<!-- ENCHANTMENT_HANDLERS -->
| | Values |
|---|---|
| `on_hit` | `attacker`, `world`, `stack`, `target`, `level` |
| `on_hurt` | `entity`, `world`, `stack`, `source`, `attacker`, `amount`, `level` |
| `on_kill` | `attacker`, `world`, `stack`, `target`, `level` |
| `on_mine` | `player`, `world`, `stack`, `pos`, `state`, `level` |
| `on_tick` | `entity`, `world`, `stack`, `slot`, `level` |
<!-- /ENCHANTMENT_HANDLERS -->

`level` is the enchantment's level. `on_hurt` runs after the wearer took damage, `on_kill` and `on_hit` for the weapon that did it, also a bow.

| | |
|---|---|
| `NAME.put_on(stack, level)` | enchants a stack and returns it |
| `NAME.level_of(x)` | the level on a stack, or on what a creature holds and wears; 0 if it has none |
| `NAME.book(level)` | an enchanted book |
| `NAME.id` | `"<mod id>:<name>"` |

## Recipes, loot, trades and tags

| | |
|---|---|
| `mod.shaped(result, pattern, key, count=1, id=...)` | |
| `mod.shapeless(result, ingredients, count=1, id=...)` | |
| `mod.smelt(ingredient, result, seconds=10, xp=0.1, blasting=False, id=...)` | |
| `mod.loot(table, item, chance=1, count=1)` | `"chests/simple_dungeon"`, `"entities/zombie"`, `"blocks/grass_block"`... |
| `mod.trade(villager, wants, gives, level=1, rare=False, uses=..., xp=..., discount=0.05, id=...)` | `"farmer"`, `"librarian"`... or `"wandering_trader"`. A price is `item`, `(item, count)` or a list of two. [More](guide/04-recipes.md#villager-trades) |
| `mod.tag(id, values, kind="item")` | `kind` can be `"block"` or `"entity_type"`. Test with `stack.is_(TAG)`, `state.is_(TAG)` or `is_("#planks")` |

## mod.advancement

`mod.advancement(id, title=..., description=..., icon=ITEM, after=PARENT)`. Without `after` it starts a new tab, with `background="stone"` (or `"adventure"`, `"husbandry"`, `"nether"`, `"end"`, or a picture in `textures/`). It also takes `frame="task"` (`"goal"`, `"challenge"`), `hidden=False`, `toast=True`, `announce=True` and `xp=0`.

What earns it (each takes one thing or a list):

| | |
|---|---|
| `get=ITEM` | has it in the inventory; `"#planks"` works |
| `eat=ITEM` | eats or drinks it |
| `place=BLOCK` | places it |
| `kill="zombie"` | kills it; `"#undead"` or a class of yours works |
| `visit="desert"` | is in that biome; `"#is_forest"` or a biome of yours works |
| `enter="nether"` | goes there; `"end"`, `"overworld"` or a dimension of yours |
| `always=True` | every player has it from the start |

All of what is listed is needed, or one of it with `any=True`. With none of them, only your code gives it.

`@mod.advancement(...)` above `def name(player):` runs the function when a player earns it. `NAME.give(player)`, `NAME.take(player)` and `NAME.has(player)` work with all of them.

## Sounds, tabs and ids

`mod.sound("roar")` uses `sounds/roar.ogg`; `files=["roar1", "roar2"]` picks one at random, and `subtitle="A roar"` is for players who can't hear it. Play it with `world.sound(ROAR, pos)`.

`mod.tab(id, name=..., icon=ITEM)` makes a creative tab. `mod.id("ruby")` is the id `yourmod:ruby`.

## Handlers

They go above a function: `@RUBY.on_use`. A function takes only the values it needs, by name. One item or block has one handler of each kind. They run on the server.

Items, from `mod.item`, `food`, `sword` and the others:

<!-- ITEM_HANDLERS -->
| | Values |
|---|---|
| `on_use` | `player`, `world`, `stack`, `hand` |
| `on_use_block` | `player`, `world`, `stack`, `hand`, `pos`, `side` |
| `on_use_entity` | `player`, `world`, `stack`, `hand`, `target` |
| `on_hit` | `attacker`, `world`, `stack`, `target` |
| `on_tick` | `holder`, `world`, `stack`, `slot` |
| `on_eat` | `player`, `world`, `stack` |
| `on_mine` | `player`, `world`, `stack`, `pos`, `state` |
<!-- /ITEM_HANDLERS -->

Blocks, from `mod.block`:

<!-- BLOCK_HANDLERS -->
| | Values |
|---|---|
| `on_use` | `player`, `world`, `pos`, `state`, `side` |
| `on_step` | `entity`, `world`, `pos`, `state` |
| `on_touch` | `entity`, `world`, `pos`, `state` |
| `on_place` | `player`, `world`, `pos`, `state` |
| `on_break` | `player`, `world`, `pos`, `state` |
| `on_random_tick` | `world`, `pos`, `state` |
| `on_tick` | `world`, `pos`, `state` |
| `on_neighbor_change` | `world`, `pos`, `state` |
| `on_shot` | `projectile`, `world`, `pos`, `state` |
<!-- /BLOCK_HANDLERS -->

`on_use` handlers count as "something happened". Return `False` to let the game continue as if there were no handler.

## Events

`@mod.on.NAME` above a function that takes any of these values. For the ones marked *can stop it*, `return False` prevents what was about to happen.

<!-- EVENTS -->
| | Values | |
|---|---|---|
| `server_start` | `server` |  |
| `server_stop` | `server` |  |
| `tick` | `server` |  |
| `player_join` | `player` |  |
| `player_leave` | `player` |  |
| `player_respawn` | `player`, `old_player` |  |
| `player_death` | `player`, `source` |  |
| `player_change_world` | `player`, `world`, `old_world` |  |
| `entity_death` | `entity`, `source`, `attacker` |  |
| `entity_hurt` | `entity`, `source`, `amount`, `attacker` | *can stop it.*  |
| `entity_damaged` | `entity`, `source`, `amount`, `attacker` |  |
| `player_kill` | `player`, `target`, `world` |  |
| `chat` | `player`, `message` | *can stop it.*  |
| `block_break` | `player`, `world`, `pos`, `state` | *can stop it.*  |
| `block_broken` | `player`, `world`, `pos`, `state` |  |
| `use_block` | `player`, `world`, `pos`, `side`, `hand` | *can stop it.*  |
| `use_item` | `player`, `world`, `stack`, `hand` | *can stop it.*  |
| `use_entity` | `player`, `world`, `target`, `hand` | *can stop it.*  |
| `attack_entity` | `player`, `world`, `target` | *can stop it.*  |
| `entity_load` | `entity`, `world` | An entity enters the world: spawned, or loaded with its chunk. |
| `sleep` | `entity`, `pos` |  |
| `wake_up` | `entity`, `pos` |  |
<!-- /EVENTS -->

Any event of the Fabric API: `@mod.on(ServerTickEvents.END_SERVER_TICK)`. There the values come by position, as in Fabric's documentation.

## Timers

`@mod.every(seconds=1)` or `@mod.every(ticks=5)` above `def f(server)`. With `client=True` it runs on each player's computer and gets `player`.

## mod.command

`@mod.command` or `@mod.command("name sub", permission="everyone")`. `permission` is `"everyone"`, `"moderator"`, `"op"`, `"admin"` or `"owner"`. The first parameter can be `player` (then only players can use it) or `source`, which has `reply(text)` and `error(text)`. The others are arguments: `int`, `long`, `float`, `str`, `bool`, `Player`, `Entity`, `list[Player]`, `list[Entity]`, `BlockPos`, `Item`, `Block`, `BlockState`, `EntityType`, `Identifier`. A last `str` takes the rest of the line.

## mod.data

`MANA = mod.data("mana", 100, saved=True, synced=False, keep_on_death=True)` or `mod.data("home", type=BlockPos)`. Without a value it starts as `0`, `0.0`, `False`, `""` or an empty list or dict. `BlockPos`, `ItemStack` and other objects start as `None`, as does any `type=X | None`. `Storage` needs a value.

`MANA[x]` reads and writes it, and `MANA.reset(x)` forgets it. `x` is a player, entity, world, chunk or block entity. It can hold `int`, `long`, `float`, `str`, `bool`, `BlockPos`, `ItemStack`, `Storage`, any game class that has a `CODEC`, and lists and dicts (with `str` keys) of them.

When you change something *inside* a list or dict (`FRIENDS[p].append("Ann")`), it is saved for players. For synced values and for blocks and chunks, assign it again so that the game notices: `FRIENDS[p] = FRIENDS[p] + ["Ann"]`.

## Block entities

`class XEntity(BlockEntity):` with `name: saved[type] = value` fields, used with `mod.block(entity=XEntity)`. A saved field without a value starts like `mod.data` does. `def tick(self)` runs on every tick, on the server. Each class belongs to one block.

`Storage(27)` has slots for items. With 9, 18, 27, 36, 45 or 54 of them `open(player, title)` shows it as a chest; any other number is for a [container](#modcontainer). It has `open(player, title)`, `get_item(i)`, `set_item(i, stack)`, `add_item(stack)`, `count_item(item)`, `is_empty()`, `clear_content()`.

`saved[...]` also works in entities.

## mod.container

`@mod.container` or `@mod.container(title="Crusher")` above `def f(menu)`. After `menu`, the function can take `player` and one block entity (`box: CrusherEntity`). Open it with `f.open(player)`, or `f.open(player, pos)` when it has a block entity.

The function runs once on both sides to place the slots, then on the player's computer for every picture, and on the server when a button is pressed. So change things only inside `if menu.button(...):`, and always make the same slots.

<!-- MENU -->
| | |
|---|---|
| `menu.player` | who has it open |
| `menu.slot(items, index, x, y, output = False, only = None)` | A slot that shows one place of a Storage. |
| `menu.slots(items, x, y, first = 0, count = -1, columns = 9, output = False, only = None)` | A grid of slots, row by row. |
| `menu.text(text, x, y, color = 0x404040)` | Writes text. |
| `menu.bar(amount, x, y, width = 60, height = 6, color = 0x3FA34D)` | A bar that is filled by amount. |
| `menu.button(text, x, y, width = 50, height = 18, enabled = True)` | A button. |
<!-- /MENU -->

`x` and `y` are pixels from the window's top left corner. The window is 176 wide and as high as needed, with the player's own inventory below what you add.

## mod.config

`@mod.config` above a class with typed values. They are read from `config/yourmod.json` when the game starts, and used as `Settings.name`.

## The client

| | |
|---|---|
| `@mod.hud` | `def f(gui, player)`, every frame |
| `@mod.key("G", name=..., hold=False)` | `def f(player)`. Letters, numbers, `F1` to `F12`, `SPACE`, `SHIFT`, `CTRL`, `ALT`, `ENTER`, `TAB`, `UP`, `DOWN`, `LEFT`, `RIGHT` |
| `@mod.every(..., client=True)` | `def f(player)` |
| `@mod.server_call` | `def f(player, ...)`: called on the client, runs on the server |
| `@mod.client_call` | `def f(player, ...)`: called on the server, runs on that player's computer |
| `open_screen(screen)`, `close_screen()` | |
| `minecraft()` | the client itself, Minecraft's `Minecraft` class |

Calls can carry `int`, `long`, `float`, `bool`, `str`, `BlockPos`, `Identifier`, `ItemStack` and lists of them.

A function that uses client classes belongs to the client. You never mark it; Pythonite works it out, and gives an error if server code needs it.

## Helpers

Pythonite adds these to Minecraft's classes. The ones without `()` are values you can read, and those marked *can be set* you can also assign.

<!-- HELPERS -->
### Player

| | |
|---|---|
| `tell(message: Text)` | Shows a message in the player's chat. |
| `actionbar(message: Text)` | Shows a message above the hotbar. |
| `title(title: Text, subtitle: Text = "", seconds: float = 3.0)` |  |
| `give(item: Item, count: int = 1)` | Gives items; what does not fit is dropped at the player's feet. |
| `give(stack: ItemStack)` | Gives items; what does not fit is dropped at the player's feet. |
| `count_item(item: Item) -> int` | How many of an item the player carries. |
| `has(item: Item, count: int = 1) -> bool` | Does the player carry at least this many of an item? |
| `take(item: Item, count: int = 1) -> bool` | Takes items away. Returns False, and takes nothing, if the player does not have enough. |
| `feed(food: int, saturation: float = 0.6)` | Fills the food bar. A full bar is 20. |
| `food -> int` | The food bar, from 0 to 20. *Can be set.* |
| `give_xp(points: int)` | Gives experience points. |
| `held_item -> ItemStack` | The stack in the main hand. |
| `creative -> bool` | Is the player in creative mode? |
| `set_cooldown(item: Item, seconds: float)` | Stops an item from being used for a while. |
| `on_cooldown(item: Item) -> bool` | Is the item cooling down? |
| `world -> World` | The world the player is in. |

### LivingEntity

| | |
|---|---|
| `add_effect(effect: Effect, seconds: float, level: int = 1, particles: bool = True)` | Adds a potion effect. level 1 is the normal strength. |
| `get_attribute(attribute: Attribute) -> float` | Reads an attribute such as "attack_damage". |
| `set_attribute(attribute: Attribute, value: float)` | Changes the base value of an attribute such as "max_health" or "scale". |
| `shoot(type: EntityType, speed: float = 1.5) -> T` | Fires a projectile where the entity looks: player.shoot("snowball", speed=2). |

### Entity

| | |
|---|---|
| `sneaking -> bool` | Is it holding the sneak key? |
| `sprinting -> bool` | Is it sprinting? |
| `name -> str` | The name as text. Set it to give a name tag. *Can be set.* |
| `pos -> Vec3` | The exact position of the feet. Set it to teleport. *Can be set.* |
| `block_pos -> BlockPos` | The block the entity is in. |
| `world -> World` | The world the player is in. |
| `look -> Vec3` | The direction it looks, one block long. Multiply it to reach further. |
| `velocity -> Vec3` | How it moves, in blocks per tick. *Can be set.* |
| `launch(x: float, y: float, z: float)` | Pushes an entity; launch(0, 1, 0) throws it up. |
| `teleport(pos: Vec3)` | Moves it to a position. |
| `teleport(x: float, y: float, z: float)` | Moves it to a position. |
| `teleport(world: ServerWorld, pos: Vec3)` | Moves it to another world. |
| `go_to(world: ResourceKey[World])` | Takes it to "overworld", "nether", "end" or one of your dimensions by its id, and puts it on the ground there. |
| `go_to(world: str)` | Takes it to "overworld", "nether", "end" or one of your dimensions by its id, and puts it on the ground there. |
| `set_on_fire(seconds: float)` | Sets it on fire. |
| `damage(amount: float, by: Entity = None) -> bool` | Hurts an entity by an amount (2 is one heart). |
| `kill()` | Kills it. |
| `nearby(radius: float) -> list[Entity]` | Every other entity within a distance. |
| `nearby(radius: float, type: a class) -> list[T]` | Every other entity of one type within a distance: player.nearby(10, Zombie). |
| `looking_at(distance: float = 5.0) -> BlockPos` | The block an entity looks at, or None. |
| `looking_at_entity(distance: float = 5.0) -> Entity` | The entity an entity looks at, or None. Blocks in between hide it. |
| `play(animation: str)` | Plays an animation of its Blockbench model once: self.play("roar"). |
| `distance(other: Entity) -> float` | How far away something else is. |

### World

| | |
|---|---|
| `get_block(pos: BlockPos) -> Block` | The block at a position. |
| `get_state(pos: BlockPos) -> BlockState` | The block and its state (direction, lit...) at a position. |
| `set_block(pos: BlockPos, state: BlockState) -> bool` | Places a block. |
| `break_block(pos: BlockPos, drop: bool = True) -> bool` | Breaks a block, with its particles and drops. |
| `fill(corner: BlockPos, other_corner: BlockPos, state: BlockState) -> int` | Fills the box between two corners. Returns how many blocks changed. |
| `is_air(pos: BlockPos) -> bool` | Is there no block? |
| `spawn(type: EntityType, pos: Vec3) -> T` | Spawns an entity and returns it. |
| `strike_lightning(pos: Vec3, harmless: bool = False)` | Strikes lightning. harmless=True only shows it. |
| `explosion(pos: Vec3, power: float = 4.0, fire: bool = False, break_blocks: bool = True)` | Makes an explosion. A creeper's power is 3, TNT's is 4. |
| `sound(sound: Sound, pos: Vec3, volume: float = 1.0, pitch: float = 1.0)` | Plays a sound that players nearby hear. |
| `particles(particle: Particle, pos: Vec3, count: int = 10, spread: float = 0.5, speed: float = 0.0, far: bool = False)` | Shows particles. |
| `drop(item: Item, pos: Vec3, count: int = 1) -> ItemEntity` | Drops an item on the ground. |
| `drop(stack: ItemStack, pos: Vec3) -> ItemEntity` | Drops a stack on the ground. |
| `entities_near(pos: Vec3, radius: float) -> list[Entity]` | Every entity within a distance of a position. |
| `nearest_player(pos: Vec3, distance: float = 64.0) -> Player` | The closest player, or None. |
| `surface(x: int, z: int) -> BlockPos` | The first free block above the ground. |
| `raining -> bool` | Is it raining? Set it to change the weather. *Can be set.* |
| `time -> int` | Time of day in ticks: 0 sunrise, 6000 noon, 13000 night, 18000 midnight. *Can be set.* |
| `is_client -> bool` | Is this the player's own copy of the world? Change things only when it is False. |
| `broadcast(message: Text)` | Shows a message to everyone. |

### Server

| | |
|---|---|
| `broadcast(message: Text)` | Shows a message to everyone. |
| `run(command: str)` | Runs a command as the server, without the slash. |
| `players -> list[Player]` | Everyone who is online. |

### BlockPos

| | |
|---|---|
| `up(n: int = 1) -> BlockPos` | The position n blocks above. |
| `down(n: int = 1) -> BlockPos` | The position n blocks below. |
| `center -> Vec3` | The middle of the block. |
| `distance(other: Vec3) -> float` | How far away something else is. |
| `box_to(corner: BlockPos) -> list[BlockPos]` | All blocks between two corners, corners included. |
| `sphere(radius: float) -> list[BlockPos]` | All blocks within a radius. |

### Vec3

| | |
|---|---|
| `distance(other: Vec3) -> float` | How far away something else is. |

### ItemStack

| | |
|---|---|
| `name -> str` | The name as text. Set it to rename the item. *Can be set.* |
| `id -> str` | The id of the item. |
| `wear(holder: LivingEntity, amount: int = 1)` | Uses up durability. |
| `read(key: str, fallback: int) -> int` | Reads a value stored on this one stack with write(). |
| `read(key: str, fallback: float) -> float` | Reads a value stored on this one stack with write(). |
| `read(key: str, fallback: str) -> str` | Reads a value stored on this one stack with write(). |
| `read(key: str, fallback: bool) -> bool` | Reads a value stored on this one stack with write(). |
| `write(key: str, value: int)` | Stores a value on this one stack. |
| `write(key: str, value: float)` | Stores a value on this one stack. |
| `write(key: str, value: str)` | Stores a value on this one stack. |
| `write(key: str, value: bool)` | Stores a value on this one stack. |

### Item

| | |
|---|---|
| `id -> str` | Its id, such as "minecraft:stick". |

### Block

| | |
|---|---|
| `id -> str` | Its id, such as "minecraft:pig". |

### EntityType

| | |
|---|---|
| `id -> str` | Its id, such as "minecraft:pig". |

### CommandSource

| | |
|---|---|
| `reply(message: Text)` | Answers the person who ran a command. |
| `error(message: Text)` | Answers with a red error message. |

### Gui

| | |
|---|---|
| `width -> int` | Width of the screen, in GUI pixels. |
| `height -> int` | Height of the screen, in GUI pixels. |
| `text(text: Text, x: int, y: int, color: int = 0xFFFFFF, shadow: bool = True)` | Draws text. |
| `centered(text: Text, x: int, y: int, color: int = 0xFFFFFF, shadow: bool = True)` | Draws text centred on x. For dark text on a panel, turn the shadow off. |
| `text_width(text: str) -> int` | How wide a text will be. |
| `rect(x: int, y: int, width: int, height: int, color: int)` | Draws a filled rectangle. |
| `image(texture: Identifier, x: int, y: int, width: int, height: int)` |  |
| `bar(x: int, y: int, width: int, height: int, amount: float, color: int)` | Draws a bar that is filled by amount, from 0 to 1. |
| `panel(x: int, y: int, width: int, height: int)` | Draws a grey panel like the background of Minecraft's own windows. |
| `slot(x: int, y: int, item: ItemStack = None)` | Draws an inventory slot, with an item in it if you give one. x and y are where the item goes, so the slot is 18 wide from x - 1. |
| `tooltip(text: Text)` | Shows text in Minecraft's own tooltip box at the mouse, on top of everything else. A new line in the text starts a new line in the box. |
| `hovered(x: int, y: int, width: int, height: int) -> bool` | Is the mouse over this rectangle? |
| `mouse_x -> int` | Where the mouse is, in GUI pixels. |
| `mouse_y -> int` | Where the mouse is, in GUI pixels. |

### Screen

| | |
|---|---|
| `draw(gui: Gui)` | Write this in your own screen to draw on top of it: def draw(self, gui). It runs after the buttons. |
| `draw_background(gui: Gui)` | Write this in your own screen to draw behind its buttons and text boxes: def draw_background(self, gui). |
| `button(text: Text, x: int, y: int, width: int, height: int, on_click: function) -> Button` | Adds a button that calls a function. |
| `text_box(x: int, y: int, width: int, height: int, text: str = "") -> EditBox` | Adds a box to type in. Its text is box.value. |

### Test

| | |
|---|---|
| `world -> World` | The world the test runs in. |
| `at(x: int, y: int, z: int) -> BlockPos` | Turns a position inside the test area into a world position. |
| `use_item(player: Player, item: Item)` | Right-clicks with an item, the way a player would. |
| `press(player: Player, label: str)` | Presses a button of the container the player has open, found by its text. |
| `shift_click(player: Player, slot: int)` | Shift-clicks a slot of the open container. Its own slots come first, in the order they were made, then 27 of the player's inventory and 9 of the hotbar. |
<!-- /HELPERS -->

## Pen

For `def draw(self, pen)` in [an entity that is not a creature](guide/08-creatures.md#things-that-are-not-alive), a projectile, a creature with a model or a [block entity](guide/07-saving.md#showing-what-a-block-holds). Sizes are in blocks, angles in degrees, and light goes from 0 to 1.

<!-- PEN -->
| | |
|---|---|
| `pen.age` | ticks with decimals; for an entity since it appears in your game, for a block the world's game time |
| `pen.move(x = 0.0, y = 0.0, z = 0.0)` | A pen that is somewhere else. |
| `pen.turn(x = 0.0, y = 0.0, z = 0.0)` | A pen that is turned. |
| `pen.facing()` |  |
| `pen.scale(size)` | A pen that draws everything bigger or smaller. |
| `pen.flat(picture, size, spin = 0.0, color = 0xFFFFFF, light = 1.0)` | A shining picture that lies flat, such as a magic circle. |
| `pen.band(picture, size, height, spin = 0.0, color = 0xFFFFFF, light = 1.0, times = 2)` | A shining picture that goes around like a crown. |
| `pen.beam(height, size, color = 0xFFFFFF, light = 1.0)` | A beam of light that goes up. |
| `pen.glow(size, color = 0xFFFFFF, light = 1.0)` | A soft ball of light. |
| `pen.fire(size, height, color = 0xFF6A1A, light = 1.0)` | Flames that go up. |
| `pen.item(item, size = 1.0, bright = False)` | The model of an item or a block, also of your own from models/. |
| `pen.model(name, animation = "", time = -1.0, size = 1.0, bright = False, color = 0xFFFFFF)` |  |
| `pen.particles(particle, count = 1, spread = 0.5, speed = 0.0)` | Shows particles where the pen is, in each tick. |
| `pen.shake(power)` | Shakes the view of players who are near. |
| `pen.flash(color = 0xFFFFFF, light = 1.0)` | Colors the whole screen of players who are near. |
<!-- /PEN -->

## Functions

| | |
|---|---|
| `await sleep(seconds)`, `await ticks(n)` | waits, in `async` functions |
| `after(seconds, function)` | runs it once, later |
| `await background(function)` | runs it away from the game's thread; it must not touch the world |
| `server()` | the running server, or `None` |
| `clamp(x, low, high)` | keeps a number between two others |
| `MINECRAFT` | the Minecraft version, for `if MINECRAFT >= "26.4":`. [Decided while building](guide/14-sharing.md#several-minecraft-versions) |
| `test_player(test)` | a player for a test |
| `open_screen(screen)`, `close_screen()` | on the player's own computer |
| `minecraft()` | the game on the player's own computer (Java's `Minecraft.getInstance()`) |
| `entity_renderer(TYPE, RendererClass)` | how an entity you registered yourself is drawn |
| `block_entity_renderer(TYPE, RendererClass)` | what a block entity draws on top of its block |
| `menu_screen(MENU, ScreenClass)` | which screen belongs to a menu you registered yourself |

## Conversions

Where the game expects one thing, you can give a simpler one:

| Expected | You can write |
|---|---|
| text (`Component`) | `"Hello"`, with colours: `"&cHello"`. `&&c` is a real `&c` |
| an item, block, entity type, effect, sound, particle or attribute | its id: `"diamond"`, `"othermod:thing"` |
| a stack | an item or its id |
| a block state | a block or its id |
| a tag | `"#planks"` |
| an id (`Identifier`) | `"minecraft:stone"` |
| a position | `(x, y, z)`, a block position, or an entity |
| an enum value, such as a direction | its name: `"up"`, `"main_hand"` |
| an effect or entity type | the function or class you made it with |
| `InteractionResult` | `True` or `False` |
| a Java function | a function or `lambda` |
| Java's `float`, `long`, arrays | `float`, `int`, lists |

Ids of the game are checked when you build. `state == "stone"`, `block == "stone"` and `stack.item == "stick"` work too.

Positions can be added, subtracted and multiplied: `pos + (0, 1, 0)`, `player.look * 3`.

## Mixins

| | |
|---|---|
| `@mixin(Class, "method", at="head")` | also `"tail"` and `"return"`. Gets `self`, the method's parameters and `ci` |
| `ci.cancel()`, `ci.return_value = x` | stops the method, at `"head"` or `"return"` |
| `@mixin.modify_return(Class, "method")` | gets `result`, returns the new one |
| `@mixin.wrap_method(Class, "method")` | gets the parameters and `original`; call `original(...)` |
| `@mixin.wrap_call(Class, "method", Other.called)` | gets `instance`, the call's parameters, `self` and `original`; call `original(instance, ...)` |
| `@mixin.modify_value(Class, "method", Other.called)` | gets `value`, returns the new one |

If several methods have the same name, use typed parameters to pick one. `"__init__"` is the constructor.

## @python

`@python` above a function with typed parameters and result. Call it with `await`. It can take and return `int`, `float`, `str`, `bool`, lists, dicts with `str` keys, and `| None` of them. NumPy numbers and arrays are converted in the result. It can be `async` itself. [Chapter 12](guide/12-python-packages.md) has the rules.

## mod.test

`@mod.test` or `@mod.test(seconds=5)` above `def f(test)`, which can be `async`. `test.world`, `test.at(x, y, z)`, `test.use_item(player, item)`, `test.use_block(BlockPos(x, y, z), player)`, `test.random_tick(BlockPos(x, y, z))`, and everything in Minecraft's `GameTestHelper`. Its own methods take positions inside the test area, without `test.at`.

## Python in Pythonite

Your code looks and behaves like Python, but it is compiled, so types are fixed when you build. Most of the time they are worked out for you.

**Type hints are needed** for the parameters of your own functions, except when the game says what they are (handlers, events, overridden methods) or when they are called `player`, `world`, `entity`, `stack`, `server` or `gui`. They are also needed for empty lists and dicts, and for variables that start as `None`: `target: Player | None = None`.

**Works:** functions with default values and keyword arguments, functions inside functions, `lambda`, classes with inheritance, `@staticmethod`, `@property`, `@dataclass`, f-strings with formats, lists, dicts, sets and tuples, comprehensions, slices, unpacking, `for`/`while` with `else`, `match`, `try`/`except`/`finally`, `raise`, `with`, `assert`, `global`, `nonlocal`, `:=`, `async`/`await`, several files, and the usual built-in functions (`len`, `range`, `sorted`, `min`, `max`, `sum`, `any`, `all`, `zip`, `enumerate`, `round`, `isinstance`...).

**The modules** `math`, `random` and `time` are built in. For other parts of Python's library, use Java's (`java.util`, `java.nio.file`, `java.time`, `java.net.http`) or a `@python` function.

**Different from Python:**

- `int` has 32 bits: above 2,147,483,647 it wraps around. Use `long(...)` for bigger numbers.
- A variable keeps one type. `x = 1` and later `x = "a"` is an error.
- A value that could be of several types must be checked with `isinstance` before you use what is special about one.
- Text is a Java string. An emoji counts as 2 characters in `len`.

**Not supported:** `yield`, `*args` and `**kwargs`, `eval`, `getattr` with a name made while running, metaclasses, decorators of your own, `await` inside `try` or `with`, and importing Python packages outside `@python` functions.
