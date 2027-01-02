# Cookbook

Short answers to "how do I...?". Each one goes into a mod that starts with `from pythonite import *` and `mod = Mod()`.

For bigger things, see the [advanced examples](advanced.md).

## Items

### A wand that shoots something

```python
@mod.item(max_count=1, cooldown=0.5)
def snow_wand(player: Player):
    player.shoot("snowball", speed=2)
```

Try `"arrow"`, `"small_fireball"`, `"wither_skull"`, `"trident"` or `"egg"`. `shoot` returns the projectile, so you can change it.

### A grappling hook

```python
@mod.item(max_count=1)
def grapple(player: Player):
    target = player.looking_at(40)
    if target:
        player.velocity = (target.center - player.pos).normalize() * 1.8
        player.fall_distance = 0
```

### A magnet

```python
from net.minecraft.world.entity.item import ItemEntity


@mod.item(max_count=1)
def magnet(player: Player):
    player.tell("Keep me in your inventory")


@magnet.on_tick
def pull(holder: Entity):
    for item in holder.nearby(8, ItemEntity):
        item.velocity = (holder.pos - item.pos).normalize() * 0.4
```

### A pickaxe that mines a 3 by 3 hole

```python
HAMMER = mod.pickaxe(material="diamond", name="Hammer")


@HAMMER.on_mine
def mine_more(player: Player, world: World, pos: BlockPos, stack: ItemStack):
    if player.sneaking:
        return
    for p in (pos + (-1, -1, -1)).box_to(pos + (1, 1, 1)):
        if world.get_state(p).is_("#mineable/pickaxe") and p.y >= pos.y:
            world.break_block(p)
            stack.wear(player)
```

### A sword with a chance of something

```python
import random

VAMPIRE_SWORD = mod.sword(material="iron", damage=5)


@VAMPIRE_SWORD.on_hit
def drink(attacker: LivingEntity, target: LivingEntity):
    if random.random() < 0.3:
        attacker.heal(2)
        attacker.world.particles("heart", attacker, count=3)
```

### Armor with a power

```python
FROST_HELMET, FROST_CHEST, FROST_LEGS, FROST_BOOTS = mod.armor("frost")


@mod.every(seconds=1)
def frost_armor(server: Server):
    for player in server.players:
        if player.get_item_by_slot("feet").item == FROST_BOOTS:
            player.add_effect("speed", 2, particles=False)
```

### Something that wears out

```python
@mod.item(durability=50)
def fire_starter(player: Player, world: World, stack: ItemStack):
    pos = player.looking_at()
    if pos and world.is_air(pos.up()):
        world.set_block(pos.up(), "fire")
        stack.wear(player)
```

### Your own enchantment

```python
@mod.enchantment(on="sword", max_level=3)
def life_steal(attacker: LivingEntity, target: LivingEntity, level: int):
    attacker.heal(level)
```

The function runs on every hit with an enchanted sword, also when a mob holds it. The enchantment is in the enchanting table, in librarians' books, in loot chests and in `/enchant` like any other, and its book is in the creative inventory.

Some only change numbers and need no function:

```python
HEAVY_BLADE = mod.enchantment(on=["sword", "axe"], max_level=3, damage=1, excludes=["sharpness"])
GIANT = mod.enchantment(on="chestplate", max_level=2, attributes={"max_health": 4})
```

For other moments, make the enchantment first and add functions to it:

```python
MOON_BOOTS = mod.enchantment(on="boots")


@MOON_BOOTS.on_tick
def light_feet(entity: LivingEntity):
    entity.add_effect("jump_boost", 2)
```

There are `on_hit`, `on_hurt`, `on_kill`, `on_mine` and `on_tick`; see the [reference](reference.md#modenchantment) and `pythonite template "Enchanted Gear"`.

## Blocks

### A landmine

```python
@mod.block(name="Landmine", hardness=0.5)
def landmine(player: Player):
    player.tell("Careful with that")


@landmine.on_step
def boom(entity: Entity, world: World, pos: BlockPos):
    if isinstance(entity, LivingEntity):
        world.set_block(pos, "air")
        world.explosion(pos, power=3)
```

### Two linked teleporters

```python
WAITING = mod.data("teleporter_waiting", type=BlockPos)


class TeleporterEntity(BlockEntity):
    target: saved[BlockPos | None] = None


TELEPORTER = mod.block(entity=TeleporterEntity, light=10)


@TELEPORTER.on_place
def link(player: Player, world: World, pos: BlockPos):
    here = world.get_block_entity(pos)
    other_pos = WAITING[player]
    if other_pos is None:
        WAITING[player] = pos
        player.tell("Now place the other one")
        return
    WAITING.reset(player)
    there = world.get_block_entity(other_pos)
    if isinstance(here, TeleporterEntity) and isinstance(there, TeleporterEntity):
        here.target = other_pos
        there.target = pos
        player.tell("&aLinked")


@TELEPORTER.on_use
def travel(player: Player, world: World, pos: BlockPos):
    e = world.get_block_entity(pos)
    if isinstance(e, TeleporterEntity) and e.target:
        player.teleport(e.target.up())
        world.sound("entity.enderman.teleport", e.target)
```

### A machine that works by itself

```python
class GeneratorEntity(BlockEntity):
    progress: saved[int] = 0

    def tick(self):
        self.progress += 1
        if self.progress >= 100:
            self.progress = 0
            self.level.drop("cobblestone", self.world_position.up())
        self.set_changed()


GENERATOR = mod.block("cobble_generator", entity=GeneratorEntity, tool="pickaxe")
```

### A building set in your own material

```python
MARBLE = mod.block(tool="pickaxe")
SLAB, STAIRS, FENCE, WALL, DOOR = mod.block_set(MARBLE)
```

[More about sets](guide/03-blocks.md#slabs-stairs-fences-walls-and-doors)

### A crop-like block that grows

```python
@mod.block(sound="grass", hardness=0, solid=False, transparent=True)
def magic_seed(player: Player):
    player.tell("Not yet...")


@magic_seed.on_random_tick
def grow(world: World, pos: BlockPos):
    world.set_block(pos, "oak_log")
    world.fill(pos.up(1), pos.up(4), "oak_log")
```

## The world

### Rain of something

```python
@mod.command(permission="op")
async def cake_rain(player: Player, seconds: int = 10):
    for i in range(seconds * 4):
        spot = player.pos + (random.uniform(-10, 10), 15, random.uniform(-10, 10))
        player.world.drop("cake", spot)
        await ticks(5)
```

### Build a house with one click

```python
@mod.item()
def instant_house(player: Player, world: World):
    a = player.block_pos + (2, 0, 2)
    b = a + (6, 4, 6)
    world.fill(a, b, "oak_planks")
    world.fill(a + (1, 1, 1), b - (1, 1, 1), "air")
    world.fill(a + (3, 1, 0), a + (3, 2, 0), "air")
    world.set_block(a + (3, 3, 3), "sea_lantern")
```

### Something every night

```python
was_night = False


@mod.every(seconds=5)
def night_falls(server: Server):
    global was_night
    night = 13000 < server.overworld().time < 23000
    if night and not was_night:
        server.broadcast("&5The night begins...")
    was_night = night
```

### Another dimension

```python
from net.minecraft.world.level import Level


@mod.command
def nether(player: Player):
    world = player.server.get_level(Level.NETHER)
    if world:
        player.teleport(world, player.pos)
```

`player.go_to(...)` moves them and puts them on the ground there. It takes `"overworld"`, `"nether"`, `"end"` or a dimension of your own.

### Your own dimension

```python
RUBY_WORLD = mod.dimension("ruby_world", biome="cherry_grove", sky="#ff6a6a")


@mod.command
def rubyworld(player: Player):
    if player.world.dimension() == RUBY_WORLD:
        player.go_to("overworld")
    else:
        player.go_to(RUBY_WORLD)
```

Type `/rubyworld` to go there and back. A new dimension appears after the game is started again, also in a world you already have.

| Option | What it does |
| --- | --- |
| `terrain=` | The shape of the land: `"normal"`, `"amplified"` (huge mountains), `"large_biomes"`, `"islands"` (in the sky), `"caves"`, `"nether"`, `"end"`, `"flat"` or `"void"`, or [a function of your own](#your-own-terrain) |
| `biome=` | One biome (`"desert"`) or several (`["plains", "desert", "snowy_taiga"]`). Without it, a normal world has all of the overworld's |
| `layers=` | For a flat world, from the bottom: `[("bedrock", 1), (Blocks.SAND, 3)]` |
| `time=` | Stops the sun: `"day"`, `"noon"`, `"sunset"`, `"night"` or `"midnight"` |
| `sky=` | A color, as `"#ff8800"`, or [a picture of your own](#your-own-sky) |
| `fog=`, `clouds=` | Colors. `clouds=False` removes them |
| `light=` | How bright dark places are, from 0 to 1 |
| `scale=` | One block walked here is this many in the overworld, as 8 in the nether |
| `mobs=False` | No animals or monsters appear by themselves |

A dimension of `"normal"` land has its own hills and rivers, not a copy of the overworld's. Your ores (`mod.ore`) turn up in it too. The `"nether"` and `"end"` terrains are shaped like the real ones.

The test worlds of [`@mod.test`](guide/13-testing.md) don't have your dimensions, so try them in the game.

Minecraft calls every world with an added dimension "experimental" and asks you to confirm when you open it. That is expected.

Colors still get darker at night. For anything this can't do, dimensions and biomes can also be [JSON files](guide/04-recipes.md#anything-else-in-json).

### Your own biome

A biome of your own starts as one of the game's, with its trees, plants and animals, and gets your colors:

```python
RUBY_GROVE = mod.biome(like="cherry_grove", grass="#d0364a", leaves="#b01030", water="#902040")
GROVES = mod.dimension("ruby_groves", biome=RUBY_GROVE, sky="#ff6a6a")
```

It takes `sky=`, `fog=`, `water=`, `grass=`, `leaves=` and `mobs=False`. A dimension can mix it with others: `biome=[RUBY_GROVE, "plains"]`. Your ores turn up in it too.

### Land for each biome

A biome can shape its own land, with its own ground and ores. One dimension can mix as many as you like, and where two meet, one slopes into the other:

```python
def spikes(column: Column):
    top = 66 + int(column.noise(scale=40) * 6)
    if column.random() < 0.02:
        top += 10
    column.fill(column.bottom, top, "stone")


MEADOW = mod.biome(like="plains", terrain="plains", grass="#40c040", ores=[("iron_ore", 20)])
PEAKS = mod.biome(like="snowy_slopes", terrain="mountains", layers=[("snow_block", 2), "stone"])
DUNES = mod.biome(like="desert", terrain="dunes", layers=[("red_sand", 3), ("red_sandstone", 5), "terracotta"])
SEA = mod.biome(like="ocean", terrain="ocean", water="#902040")
SPIKES = mod.biome(like="plains", terrain=spikes, layers=[("crimson_nylium", 1), "netherrack"], ores=[("gold_ore", 6, (20, 60))])

ISLES = mod.dimension("isles", layout="archipelago", biome=[MEADOW, PEAKS, DUNES, SEA, SPIKES], biome_size=100)
```

| On `mod.biome` | What it sets |
| --- | --- |
| `terrain=` | `"flat"`, `"plains"`, `"hills"`, `"mountains"`, `"plateau"`, `"dunes"`, `"ocean"`, or your own `def land(column)` |
| `layers=` | The ground from the surface down, as `(block, how thick)`. The last one, without a number, is everything below |
| `ores=` | Blocks in veins: `RUBY_ORE`, `("iron_ore", 20)` (veins per chunk), or `("gold_ore", 4, (-60, 0))` (and heights) |

| On `mod.dimension` | What it sets |
| --- | --- |
| `layout=` | `"archipelago"`, `"continents"`, or your own `def layout(place)`. Without it there is land everywhere |
| `island_size=` | How wide an island or a continent of the ready-made layouts is, in blocks |
| `biome_size=` | About how many blocks across a patch of one biome is (200) |
| `blend=` | How many blocks around are mixed where biomes meet (24). `0` makes walls |
| `sea=` | The height of the water under a layout (63) |

A layout of your own says how high the ground is in general at each place, and may choose the biome. Each biome puts its own hills on top, and under the sea level it is sea:

```python
def rings(place: Place):
    d = place.nearest(300) + place.noise(scale=80) * 30      # blocks from the middle of an island
    place.height = 45 + max(0.0, min(1.0, (130 - d) / 40)) * 24
    if d < 40:
        place.biome = PEAKS                                  # every island has a mountain in the middle


RINGS = mod.dimension("rings", layout=rings, biome=[MEADOW, PEAKS, DUNES, SEA], biome_size=100)
```

`place.x`, `place.z`, `place.noise(scale, octaves, layer)`, `place.nearest(spacing, layer)` and `place.random()` are there to work with. With a layout, an `"ocean"` biome is used where the ground is under water, and the others on land. In a biome's own function, the height you build is counted from 66: build there for level ground, higher for hills.

### Plants and buildings

A biome lists what grows and stands in it. `decorations=` takes your own patches and the game's decorations by name, and `structures=` takes your buildings:

```python
RUBY_FLOWER = mod.plant()
FLOWERS = mod.scatter(RUBY_FLOWER, every=2, size=40)
HUT = mod.structure("hut", spacing=8, loot="chests/simple_dungeon",
                    layers=[["#####", "#####", "#####"],
                            ["#. .#", "#  C#", "#####"]],
                    key={"#": Blocks.OAK_PLANKS, "C": Blocks.CHEST})

FIELDS = mod.biome(like="plains", vegetation=False,
                   decorations=[FLOWERS, "patch_pumpkin"], structures=[HUT])
```

In `layers=` the bottom layer comes first, a dot is air and a space keeps what was there.

`vegetation=False` leaves out the trees and plants that `like=` would bring. Without a biome, say where with `where="overworld"`, `"nether"`, `"end"` or a biome of the game.

The easiest way to make a building is to build it in the game:

1. Start the game with `pythonite run`, open a creative world and build it.
2. Give yourself a structure block with `/give @s structure_block`, and place it at a low corner of the building.
3. In its screen, choose **Save**, name it `ruby_shrine`, set the size so that the box holds the building, and press **SAVE**.
4. Copy `run/<version>/saves/<world>/generated/minecraft/structure/ruby_shrine.nbt` to `structures/ruby_shrine.nbt` in your mod.

<!-- plain -->
```python
SHRINE = mod.structure("ruby_shrine", loot="chests/simple_dungeon", where="overworld")
```

New land gets it; land you have already walked through stays as it is. `/locate structure <mod id>:ruby_shrine` finds the nearest one.

### Your own portal

A portal takes players into a dimension without a command:

```python
RUBY = mod.item()
RUBY_BLOCK = mod.block()

mod.portal(GROVES, frame=RUBY_BLOCK)
```

Build an upright frame of ruby blocks like the nether's (at least 2 wide and 3 high inside, no corners needed), use flint and steel on it, and walk in. A matching portal is made on the other side, and it leads back to the overworld.

The frame can have your own shape, and your own item can light it. Draw the shape as rows of text, top row first: `#` is the `frame=` block, a dot is where the portal appears, a space can be anything, and `key=` gives other letters their block:

```python
mod.portal("nether", frame=Blocks.DEEPSLATE_BRICKS, light=RUBY, id="ruby_arch",
           shape=[" #G# ",
                  "#...#",
                  "#...#",
                  "#...#",
                  "#####"],
           key={"G": Blocks.GLOWSTONE}, color="#ff2040")
```

With `flat=True` the shape lies on the ground, as the end's portal does. `to=` is your dimension, `"nether"` or `"end"`. The portal's picture is made from `color=`; to draw your own, save it as `textures/block/<id>.png`. The id is the dimension's name plus `_portal` unless you write `id=`.

### Your own terrain

Write a function that builds one column of the world, and pass it as `terrain=`:

```python
import math


def land(column: Column):
    top = 70 + int(column.noise(scale=90) * 24 + math.sin(column.x / 12) * 3)
    column.fill(column.bottom, top - 4, "stone")
    column.fill(top - 3, top - 1, "dirt")
    column.set(top, "grass_block")
    if top < 63:
        column.fill(top + 1, 63, "water")
    for y in range(20, 60):
        if column.noise_at(y, scale=18) > 0.45:      # caves
            column.set(y, "air")


WAVES = mod.dimension("waves", terrain=land)
```

The game calls it for every `column.x` and `column.z` of new land. The column starts empty.

| In the function | What it does |
| --- | --- |
| `column.x`, `column.z` | Where this column is |
| `column.set(y, block)` | One block |
| `column.fill(low, high, block)` | Every block between two heights |
| `column.get(y)` | The block that is there now |
| `column.noise(scale=64, octaves=3, layer=0)` | From -1 to 1, changing smoothly: hills. A bigger `scale` makes wider ones; another `layer` gives another pattern |
| `column.noise_at(y, scale=32, layer=0)` | The same, changing with the height too: caves and floating land |
| `column.random()` | From 0 to 1, the same again when the world is made again |
| `column.bottom`, `column.top` | The lowest and highest height |

Trees, grass and ores of the dimension's `biome=` grow on your land by themselves. Use `column.noise` and `column.random` instead of Python's `random`, so that the same world comes out again. Land that already exists doesn't change when you edit the function.

### Your own sky

Save a picture as `textures/sky/stars.png` and write `sky="stars"`. It goes all around the player, so it should be twice as wide as it is tall, for example 2048 x 1024. This is called a panorama (or "equirectangular"), and many sites and drawing programs make them. The middle of the picture is north, the top edge is straight up and the bottom edge straight down. The left and right edges meet, so make them match.

The picture is there day and night, instead of the sun, moon and stars. Far land still fades into the fog, so pick a `fog=` color that is close to the picture's horizon.

## Players

### A kit for new players

```python
HAS_KIT = mod.data("has_kit", False)


@mod.on.player_join
def starter_kit(player: Player):
    if not HAS_KIT[player]:
        HAS_KIT[player] = True
        player.give("iron_sword")
        player.give("bread", 16)
        player.tell("&6Have fun!")
```

### Money

```python
MONEY = mod.data("money", 0, synced=True)


@mod.command
def pay(player: Player, target: Player, amount: int):
    if amount <= 0 or MONEY[player] < amount:
        return "&cYou don't have that much"
    MONEY[player] -= amount
    MONEY[target] += amount
    target.tell(f"&a{player.name} paid you {amount}")
    return f"Paid {amount} to {target.name}"
```

### Double jump

```python
jumps = 0


@mod.key("SPACE", name="Double jump")
def air_jump(player: Player):
    if not player.on_ground():
        jump_again()


CAN_JUMP = mod.data("can_jump", True, saved=False)


@mod.server_call
def jump_again(player: Player):
    if CAN_JUMP[player] and not player.on_ground():
        CAN_JUMP[player] = False
        player.velocity = (player.velocity.x, 0.6, player.velocity.z)
        player.fall_distance = 0


@mod.every(ticks=1)
def landed(server: Server):
    for player in server.players:
        if player.on_ground():
            CAN_JUMP[player] = True
```

### A scoreboard on the screen

```python
KILLS = mod.data("kills", 0, synced=True)


@mod.on.player_kill
def count_kill(player: Player):
    KILLS[player] += 1


@mod.hud
def show_kills(gui: Gui, player: Player):
    label = f"Kills: {KILLS[player]}"
    gui.rect(gui.width - gui.text_width(label) - 12, 6, gui.text_width(label) + 8, 14, 0x80000000)
    gui.text(label, gui.width - gui.text_width(label) - 8, 9)
```

## Creatures

### Make a normal mob special

```python
from net.minecraft.world.entity.animal.chicken import Chicken


@mod.on.entity_load
def giant_chickens(entity: Entity):
    if isinstance(entity, Chicken) and random.random() < 0.1:
        entity.set_attribute("scale", 4)
```

### A boss with a health bar

```python
from net.minecraft.world.entity.monster.zombie import Zombie


@mod.entity(health=300, damage=12, size=(1.2, 3.9), boss_bar="red")
class ZombieKing(Zombie):
    def tick(self):
        super().tick()
        if not self.world.is_client and self.tick_count % 100 == 0:
            self.world.spawn("zombie", self)

    def is_sun_sensitive(self):
        return False
```

## The internet

### Ask a web service

```python
@python
def fetch_joke() -> str:
    import json
    import urllib.request
    with urllib.request.urlopen("https://official-joke-api.appspot.com/random_joke", timeout=10) as r:
        joke = json.load(r)
    return f"{joke['setup']} {joke['punchline']}"


@mod.command
async def joke(player: Player):
    player.tell(await fetch_joke())
```
