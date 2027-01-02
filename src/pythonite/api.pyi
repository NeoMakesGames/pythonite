MINECRAFT: str
"""The version this jar is made for. Decided while building: if MINECRAFT >= "26.4":"""

class Food:
    """How filling a food is: Food(8, 0.9, always_edible=True)"""
    def __init__(self, nutrition: int = 4, saturation: float = 0.6, always_edible: bool = False) -> None: ...

class long(int):
    """A 64-bit whole number. Normal int values go up to about 2 billion."""

_F = _t.TypeVar("_F")
_C = _t.TypeVar("_C", bound=type)
_S = _t.TypeVar("_S")
_R = _t.TypeVar("_R")
_P = _t.ParamSpec("_P")
class _Deco:
    def __call__(self, f: _F) -> _F: ...
saved = _t.Annotated[_S, "saved with the world"]
"""A field that is saved with the world: count: saved[int] = 0"""

class SimpleItem(Item):
    @_t.overload
    def __call__(self, f: _C) -> _C: ...
    @_t.overload
    def __call__(self, f: _t.Callable[..., _t.Any]) -> _t.Self: ...
    on_use: _Deco
    """@ITEM.on_use  def f(#EasyItem.on_use#)"""
    on_use_block: _Deco
    """@ITEM.on_use_block  def f(#EasyItem.on_use_block#)"""
    on_use_entity: _Deco
    """@ITEM.on_use_entity  def f(#EasyItem.on_use_entity#)"""
    on_hit: _Deco
    """@ITEM.on_hit  def f(#EasyItem.on_hit#)"""
    on_tick: _Deco
    """@ITEM.on_tick  def f(#EasyItem.on_tick#): every tick while it is carried"""
    on_eat: _Deco
    """@ITEM.on_eat  def f(#EasyItem.on_eat#)"""
    on_mine: _Deco
    """@ITEM.on_mine  def f(#EasyItem.on_mine#)"""

class SimpleBlock(Block):
    @_t.overload
    def __call__(self, f: _C) -> _C: ...
    @_t.overload
    def __call__(self, f: _t.Callable[..., _t.Any]) -> _t.Self: ...
    on_use: _Deco
    """@BLOCK.on_use  def f(#EasyBlock.on_use#)"""
    on_step: _Deco
    """@BLOCK.on_step  def f(#EasyBlock.on_step#)"""
    on_touch: _Deco
    """@BLOCK.on_touch  def f(#EasyBlock.on_touch#): for blocks with solid=False"""
    on_place: _Deco
    """@BLOCK.on_place  def f(#EasyBlock.on_place#)"""
    on_break: _Deco
    """@BLOCK.on_break  def f(#EasyBlock.on_break#)"""
    on_tick: _Deco
    """@BLOCK.on_tick  def f(#EasyBlock.on_tick#): runs after world.schedule_tick(pos, BLOCK, ticks)"""
    on_random_tick: _Deco
    """@BLOCK.on_random_tick  def f(#EasyBlock.on_random_tick#): now and then, like crops"""
    on_neighbor_change: _Deco
    """@BLOCK.on_neighbor_change  def f(#EasyBlock.on_neighbor_change#)"""
    on_shot: _Deco
    """@BLOCK.on_shot  def f(#EasyBlock.on_shot#)"""

from net.minecraft.core import Holder as _Holder
from net.minecraft.world.item.enchantment import Enchantment as _Enchantment
from net.minecraft.world.item.alchemy import Potion as _Potion

class SimpleLiquid(Block):
    """What mod.liquid makes."""
    on_touch: _Deco
    """@LIQUID.on_touch  def f(#EasyLiquid.on_touch#): every tick, for everything in it"""
    bucket: Item
    """The bucket that holds it, for recipes and player.give"""

class SimpleEnchantment:
    """What mod.enchantment makes."""
    def __call__(self, f: _F) -> SimpleEnchantment: ...
    id: str
    def holder(self) -> _Holder[_Enchantment]:
        """The enchantment as the game knows it, while a world is running."""
    def level_of(self, x: ItemStack | LivingEntity) -> int:
        """Its level on a stack, or on what a creature holds and wears; 0 if it has none."""
    def put_on(self, stack: ItemStack, level: int) -> ItemStack:
        """Enchants the stack and returns it."""
    def book(self, level: int) -> ItemStack:
        """An enchanted book with it."""
    on_hit: _Deco
    """@NAME.on_hit  def f(#EasyEnchantment.on_hit#)"""
    on_hurt: _Deco
    """@NAME.on_hurt  def f(#EasyEnchantment.on_hurt#): after the wearer took damage"""
    on_kill: _Deco
    """@NAME.on_kill  def f(#EasyEnchantment.on_kill#)"""
    on_mine: _Deco
    """@NAME.on_mine  def f(#EasyEnchantment.on_mine#)"""
    on_tick: _Deco
    """@NAME.on_tick  def f(#EasyEnchantment.on_tick#): while it is held or worn"""

class SimplePotion:
    """What mod.potion makes."""
    id: str
    longer: SimplePotion
    """What redstone makes of it; None with longer=False."""
    stronger: SimplePotion
    """What glowstone dust makes of it; None with stronger=False."""
    def holder(self) -> _Holder[_Potion]:
        """The potion as the game knows it."""
    def bottle(self) -> ItemStack:
        """A bottle of it, to drink."""
    def splash(self) -> ItemStack:
        """One to throw."""
    def lingering(self) -> ItemStack:
        """One that leaves a cloud."""
    def arrow(self) -> ItemStack:
        """A tipped arrow of it."""

class Data(_t.Generic[T]):
    """A value stored on each player, entity, world, chunk or block entity: MANA[player] = 5"""
    def __getitem__(self, target: object) -> T: ...
    def __setitem__(self, target: object, value: T) -> None: ...
    def reset(self, target: object) -> None: ...

class _Container:
    """What @mod.container makes. Open it for a player: crusher_menu.open(player, pos)"""
    def open(self, player: Player, at: BlockPos | BlockEntity = ...) -> None:
        """Opens it. For a container with a block entity, at is the block entity or where it is."""

class _ContainerDeco:
    def __call__(self, f: _t.Callable[..., object]) -> _Container: ...

class _AdvancementDeco(Advancement):
    def __call__(self, f: _F) -> _F: ...

import net.minecraft.world.entity.ai.goal
_G = _t.ParamSpec("_G")

class _Goal(_t.Generic[_G]):
    """What @mod.goal makes: a goal that creatures can be given."""
    def __call__(self, *args: _G.args, **kwargs: _G.kwargs) -> net.minecraft.world.entity.ai.goal.Goal:
        """The goal for one creature, to use like Minecraft's own: self.goal_selector.add_goal(2, shout(self))"""
    def give(self, mob: Mob, priority: int = ...) -> None:
        """Gives this goal to one creature, of the game or your own. It keeps it, also after the world is loaded again.

        Args:
            mob: the creature
            priority: how important it is for this one; the number of @mod.goal if you leave it out
        """
    def take(self, mob: Mob) -> None:
        """Takes the goal away again."""
    @_t.overload
    def __get__(self, mob: None, owner: type) -> _Goal[_G]: ...
    @_t.overload
    def __get__(self, mob: object, owner: type) -> _t.Callable[..., _t.Any]: ...

class _GoalDeco:
    def __call__(self, f: _t.Callable[_G, _t.Any]) -> _Goal[_G]: ...

class _On:
    """@mod.on.player_join and the other events; @mod.on(SomeFabricEvent.EVENT) for any other one."""
    def __call__(self, event: object) -> _Deco: ...
#EVENTS#

_Ingredient: _t.TypeAlias = _t.Union[Item, Block, _ids.ItemId]
_Where: _t.TypeAlias = _t.Union[str, ResourceKey[Biome], ResourceKey[World], list[_t.Union[str, ResourceKey[Biome], ResourceKey[World]]]]
_Price: _t.TypeAlias = _t.Union[_Ingredient, tuple[_Ingredient, int]]
_Villager: _t.TypeAlias = _t.Literal["armorer", "butcher", "cartographer", "cleric", "farmer", "fisherman", "fletcher", "leatherworker", "librarian", "mason", "shepherd", "toolsmith", "weaponsmith", "wandering_trader"]
_Text: _t.TypeAlias = _t.Union[str, Text]

class Mod:
    """Your mod. Write `mod = Mod()` near the top of main.py."""
    def __init__(self, id: str = ...) -> None: ...

    on: _On

    # things you make by calling
    def item(self, id: str = ..., *, name: str = ..., texture: str = ..., model: str = ..., color: int = ..., max_count: int = 64, food: Food | int = ..., durability: int = ..., rarity: _t.Literal["common", "uncommon", "rare", "epic"] = "common", fireproof: bool = False, enchantability: int = ..., glint: bool = False, cooldown: float = ..., tooltip: _Text | list[_Text] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleItem:
        """A new item. Also a decorator: @mod.item() above a function that runs on right-click, or above a class that extends Item."""
    def food(self, id: str = ..., *, food: Food | int = 4, name: str = ..., texture: str = ..., max_count: int = 64, tooltip: _Text | list[_Text] = ..., rarity: str = ..., tags: list[str] = ..., tab: str = ...) -> SimpleItem:
        """Something to eat. food is the number of half drumsticks, or Food(...)."""
    def sword(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 3, speed: float = -2.4, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def pickaxe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1, speed: float = -2.8, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def axe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def shovel(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1.5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def hoe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 0, speed: float = -1.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def tool_material(self, id: str = ..., *, durability: int = 1000, speed: float = 8, damage: float = 3, enchantability: int = 12, mines_like: _t.Literal["wood", "stone", "copper", "iron", "gold", "diamond", "netherite"] = "diamond", repair: _Ingredient = ...) -> ToolMaterial:
        """What tools are made of. Pass it as material=."""
    def armor(self, id: str = ..., *, defense: list[int] = [3, 8, 6, 3], durability: int = 33, toughness: float = 0, knockback_resistance: float = 0, enchantability: int = 10, repair: _Ingredient = ..., name: str = ..., color: int = ..., tab: str = ...) -> tuple[SimpleItem, SimpleItem, SimpleItem, SimpleItem]:
        """Four pieces: HELMET, CHEST, LEGS, BOOTS = mod.armor("ruby", defense=[3, 8, 6, 3])"""
    def block(self, id: str = ..., *, name: str = ..., texture: str | dict[str, str] = ..., model: str = ..., color: int = ..., hardness: float = 1.5, resistance: float = ..., tool: _t.Literal["pickaxe", "axe", "shovel", "hoe"] = ..., level: _t.Literal["stone", "iron", "diamond"] = ..., needs_tool: bool = ..., light: int = 0, sound: _t.Literal[#SOUNDS#] = "stone", transparent: bool = False, solid: bool = True, drops: _Ingredient | None = ..., drop_count: int = 1, entity: type[BlockEntity] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleBlock:
        """A new block, with its item. Also a decorator: @mod.block() above a function that runs on right-click, or above a class that extends Block."""
    def block_set(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main") -> tuple[Block, Block, Block, Block, Block]:
        """A slab, stairs, a fence, a wall and a door that match a block: SLAB, STAIRS, FENCE, WALL, DOOR = mod.block_set(RUBY_BLOCK)"""
    def slab(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main") -> Block:
        """A half block that matches a block. mod.slab(RUBY_BLOCK)"""
    def stairs(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main") -> Block:
        """Stairs that match a block. mod.stairs(RUBY_BLOCK)"""
    def fence(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main") -> Block:
        """A fence that matches a block. mod.fence(RUBY_BLOCK)"""
    def wall(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main") -> Block:
        """A wall that matches a block. mod.wall(RUBY_BLOCK)"""
    def door(self, of: _Ingredient, *, name: str = ..., texture: str | dict[str, str] = ..., id: str = ..., recipe: bool = True, tab: str = "main", needs_redstone: bool = False) -> Block:
        """A door that matches a block. Its pictures can be textures/<id>_top.png and _bottom.png."""
    def liquid(self, id: str = ..., *, like: _t.Literal["water", "lava"] = "water", color: str | int = ..., damage: float = ..., fire: float = ..., light: int = ..., spread: int = ..., flow_time: float = ..., infinite: bool = False, cools_into: _Ingredient = ..., death: str = ..., texture: str = ..., name: str = ..., tab: str = ..., tags: list[str] = ...) -> SimpleLiquid:
        """A liquid of your own, such as acid or molten metal, with its bucket (ACID.bucket). It is placed and asked for like a block.

        Args:
            id: its id, such as "acid"; made from the variable if you leave it out
            like: "water" (runs fast, you can swim and drown in it) or "lava" (thick, glows, burns and hurts)
            color: its colour, such as 0x60E020
            damage: what it takes from a living thing, twice a second; 2 is one heart. 0 for "water", 4 for "lava"
            fire: how many seconds things burn; 0 for "water", 15 for "lava"
            light: how much it shines, from 0 to 15
            spread: how many blocks it flows, from 1 to 7; 7 for "water", 3 for "lava"
            flow_time: seconds to flow one block; 0.25 for "water", 1.5 for "lava"
            infinite: True, and two still blocks beside each other make a third, as water does
            cools_into: the block a still one turns into when water touches it
            death: what follows the player's name when it kills, such as "dissolved in acid"
            texture: a picture in textures/block/ without .png, normally the id; the flowing one ends in _flow
            name: what players see; made from the id if you leave it out
            tab: the creative tab of the bucket
            tags: groups of the game that it belongs to, as a fluid

        ```python
        ACID = mod.liquid("acid", color=0x60E020, damage=2, death="dissolved in acid")
        ```
        """
    def ore(self, block: _Ingredient, *, size: int = 8, per_chunk: int = 8, y: tuple[int, int] = (-64, 32), where: _t.Literal["overworld", "nether", "end"] = "overworld") -> None:
        """Makes a block appear underground in new chunks."""
    def biome(self, id: str = ..., *, like: str = "plains", sky: str | int = ..., fog: str | int = ..., water: str | int = ..., grass: str | int = ..., leaves: str | int = ..., terrain: _t.Literal["flat", "plains", "hills", "mountains", "plateau", "dunes", "ocean"] | _t.Callable[[Column], None] = ..., layers: list[_Ingredient | tuple[_Ingredient, int]] = ..., ores: list[_Ingredient | tuple[_Ingredient, int] | tuple[_Ingredient, int, tuple[int, int]]] = ..., decorations: list[ResourceKey[PlacedFeature] | str] = ..., structures: list[ResourceKey[Structure]] = ..., vegetation: bool = True, mobs: bool = True) -> ResourceKey[Biome]:
        """A biome of your own, for your dimensions."""
    def dimension(self, id: str = ..., *, terrain: _t.Literal["normal", "amplified", "large_biomes", "islands", "caves", "nether", "end", "flat", "void"] | _t.Callable[[Column], None] = "normal", biome: str | ResourceKey[Biome] | list[str | ResourceKey[Biome]] = ..., layers: list[tuple[_Ingredient, int]] = ..., layout: _t.Literal["archipelago", "continents"] | _t.Callable[[Place], None] = ..., island_size: int = ..., biome_size: int = 200, blend: int = 24, sea: int = 63, time: _t.Literal["day", "noon", "sunset", "night", "midnight"] = ..., sky: str | int = ..., fog: str | int = ..., clouds: str | int | bool = ..., light: float = ..., scale: float = ..., mobs: bool = True) -> ResourceKey[World]:
        """A world of your own. Take a player there with player.go_to(RUBY_WORLD)."""
    def plant(self, id: str = ..., *, texture: str = ..., on: _Ingredient | list[_Ingredient] = ..., drops: _Ingredient | None = ..., drop_count: int = 1, light: int = ..., color: int = ..., tab: str = "main", name: str = ..., tags: list[str] = ...) -> Block:
        """A flower, mushroom or small bush."""
    def scatter(self, block: _Ingredient, *, every: int = 4, size: int = 24, on: _Ingredient | list[_Ingredient] = ..., where: _Where = ..., y: tuple[int, int] = ..., id: str = ...) -> ResourceKey[PlacedFeature]:
        """Patches of a block over the ground of new land."""
    def structure(self, id: str = ..., *, loot: str = ..., spacing: int = 24, where: _Where = ..., y: tuple[int, int] = ..., layers: list[list[str]] = ..., key: dict[str, _Ingredient] = ...) -> ResourceKey[Structure]:
        """A building that turns up in new land: structures/<id>.nbt, saved with a structure block."""
    def portal(self, to: ResourceKey[World] | str, *, frame: _Ingredient, light: _Ingredient = "flint_and_steel", shape: list[str] = ..., key: dict[str, _Ingredient] = ..., flat: bool = False, color: str | int = ..., id: str = ..., name: str = ...) -> None:
        """A portal to a dimension: a frame that players build and light."""
    def shaped(self, result: _Ingredient, pattern: list[str], key: dict[str, _Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe with a shape: mod.shaped(SWORD, ["r", "r", "s"], {"r": RUBY, "s": "stick"})"""
    def shapeless(self, result: _Ingredient, ingredients: list[_Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe where the order does not matter."""
    def smelt(self, ingredient: _Ingredient, result: _Ingredient, *, seconds: float = 10, xp: float = 0.1, blasting: bool = False, id: str = ...) -> None:
        """A furnace recipe; blasting=True adds the blast furnace too."""
    def trade(self, villager: _Villager, wants: _Price | list[_Price], gives: _Price, *, level: int = 1, rare: bool = False,
              uses: int | None = None, xp: int | None = None, discount: float = 0.05, id: str | None = None) -> None:
        """Something a villager ("farmer", "librarian"... or "wandering_trader") buys or sells. A price is an item or (item, count)."""
    def loot(self, table: str, item: _Ingredient, *, chance: float = 1, count: int = 1) -> None:
        """Adds an item to a loot table of the game, such as "chests/simple_dungeon" or "entities/zombie"."""
    def advancement(self, id: str = ..., *, title: str = ..., description: str = ..., icon: _Ingredient = ..., after: Advancement | str = ..., get: _Ingredient | list[_Ingredient] = ..., eat: _Ingredient | list[_Ingredient] = ..., place: _Ingredient | list[_Ingredient] = ..., kill: str | type[Entity] | list[str | type[Entity]] = ..., visit: str | ResourceKey[Biome] | list[str | ResourceKey[Biome]] = ..., enter: str | ResourceKey[World] | list[str | ResourceKey[World]] = ..., any: bool = False, always: bool = False, frame: _t.Literal["task", "goal", "challenge"] = "task", hidden: bool = False, toast: bool = True, announce: bool = True, background: str = "stone", xp: int = 0) -> _AdvancementDeco:
        """An advancement of your own. Also a decorator: the function runs when a player earns it.

        Args:
            id: its id; without one it is the variable's or the function's name
            title: its name in the game
            description: the text under the name
            icon: the item shown for it; by default one that fits what it takes
            after: the advancement it follows: one of yours, or one of the game's such as "story/mine_stone". Without it, it starts a new tab.
            get: earned by having this item; a list means all of them
            eat: earned by eating or drinking this
            place: earned by placing this block
            kill: earned by killing this creature: "zombie", "#undead" or a class of yours
            visit: earned by being in this biome
            enter: earned by going to this dimension: "nether", "end", "overworld" or one of yours
            any: one of the things listed is enough
            always: every player has it from the start, without a message; for the start of a tab
            frame: the shape around the icon; "challenge" has its own sound
            hidden: not shown until it is earned
            toast: a notice appears in the corner
            announce: everyone reads in the chat who earned it
            background: for the start of a tab: "stone", "adventure", "husbandry", "nether", "end" or a picture in textures/
            xp: experience points the player gets
        """
    def tag(self, id: str, values: list[_Ingredient] = [], *, kind: _t.Literal["item", "block", "entity_type"] = "item") -> TagKey:
        """A named group. Test it with stack.is_(TAG) or state.is_(TAG)."""
    def tab(self, id: str = ..., *, name: str = ..., icon: _Ingredient = ...) -> str:
        """A creative tab. Put things in it with tab="its id"."""
    def sound(self, id: str = ..., *, files: list[str] = ..., subtitle: str = ...) -> Sound:
        """A sound from sounds/<name>.ogg. Play it with world.sound(SOUND, pos)."""
    @_t.overload
    def data(self, id: str, default: T, *, saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]: ...
    @_t.overload
    def data(self, id: str, default: T = ..., *, type: type[T], saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]:
        """A value stored on every player, entity, world, chunk or block entity."""
    def id(self, path: str) -> Identifier:
        """mod.id("ruby") is the id "yourmod:ruby"."""

    # decorators
    def command(self, name: str = ..., *, permission: _t.Literal["everyone", "moderator", "op", "admin", "owner"] = "everyone") -> _Deco:
        """A chat command. The function's parameters become its arguments, and returned text is the answer."""
    def every(self, seconds: float = ..., *, ticks: int = ..., client: bool = False) -> _Deco:
        """Runs a function again and again."""
    def effect(self, id: str = ..., *, name: str = ..., kind: _t.Literal["beneficial", "harmful", "neutral"] = "neutral", color: int = ..., every: float = 1) -> _Deco:
        """A potion effect; the function (entity, level) runs while it lasts."""
    def potion(self, effect: str | object, *, reagent: _Ingredient, base: str | SimplePotion = "awkward", seconds: float = 180, level: int = 1, longer: bool = True, stronger: bool = True, id: str = ..., name: str = ...) -> SimplePotion:
        """A potion of an effect, brewed in a brewing stand: mod.potion(my_effect, reagent="emerald")"""
    def enchantment(self, id: str = ..., *, on: _Ingredient | str | list[_Ingredient | str], name: str = ..., max_level: int = 1, weight: int = 5, treasure: bool = False, curse: bool = False, excludes: list[object] = ..., damage: float = ..., protection: float = ..., attributes: dict[str, float] = ..., every: float = 1, slot: _t.Literal["mainhand", "offhand", "hand", "head", "chest", "legs", "feet", "armor", "any"] = ...) -> SimpleEnchantment:
        """An enchantment of your own. Also a decorator: @mod.enchantment(on="sword") above a function that runs on every hit."""
    def entity(self, id: str = ..., *, name: str = ..., texture: str = ..., health: float = ..., speed: float = ..., damage: float = ..., armor: float = ..., follow_range: float = ..., knockback_resistance: float = ..., size: tuple[float, float] = (0.6, 1.8), category: str = ..., model: str = ..., gravity: float = ..., item: _Ingredient = ..., fireproof: bool = False, save: bool = True, spawn_egg: bool = True, color: int = ..., spawns_in: _t.Literal["overworld", "nether", "end"] = ..., spawn_weight: int = 20, group: tuple[int, int] = (1, 3), tab: str = ..., boss_bar: _t.Literal["pink", "blue", "red", "green", "yellow", "purple", "white"] = ..., goals: list[_t.Literal["swim", "flee_players", "melee", "wander", "watch_players", "look_around", "fight_back", "target_players"] | _Goal[...]] = ...) -> _Deco:
        """A creature, or a thing in the world. Goes on a class that extends Monster, Zombie, Animal, Pig..., or Entity or Projectile.
        models/<id>.bbmodel from Blockbench is its look; model= names another one. gravity= and item= are for projectiles. boss_bar="red" gives a creature a health bar at the top of the screen."""
    def key(self, key: str, *, name: str = ..., hold: bool = False) -> _Deco:
        """Runs a function (player) on the player's own computer when a key is pressed."""
    @_t.overload
    def container(self, f: _t.Callable[..., object], /) -> _Container: ...
    @_t.overload
    def container(self, *, title: str = ...) -> _ContainerDeco:
        """A window with slots, text, bars and buttons: def f(menu) or def f(menu, box: MyBlockEntity)"""
    def hud(self, f: _F) -> _F:
        """Draws on the screen every frame: def f(gui, player)"""
    def server_call(self, f: _t.Callable[_t.Concatenate[_t.Any, _P], _t.Any]) -> _t.Callable[_P, None]:
        """Called on the player's computer, runs on the server: def f(player, ...)"""
    def client_call(self, f: _F) -> _F:
        """Called on the server, runs on that player's computer: def f(player, ...)"""
    @_t.overload
    def goal(self, f: _t.Callable[_G, _t.Any]) -> _Goal[_G]: ...
    @_t.overload
    def goal(self, priority: int = 2, *, when: _t.Callable[..., object] = ..., cooldown: float = 0, moves: bool = True, mobs: list[_ids.EntityId] = ...) -> _GoalDeco:
        """Something creatures do: above a function def f(mob), or above a method of a creature's class."""
    def config(self, c: type) -> _t.Any:
        """Settings that players can change in config/yourmod.json."""
    def test(self, f: _t.Any = ..., *, seconds: float = 5) -> _t.Any:
        """A test that runs inside the game with `pythonite test`: def f(test)"""

class mixin:
    """Runs a function inside one of the game's own methods: @mixin(Creeper, "tick", at="tail")"""
    def __init__(self, target: type, method: str, at: _t.Literal["head", "tail", "return"] = "head") -> None: ...
    def __call__(self, f: _F) -> _F: ...
    @staticmethod
    def wrap_method(target: type, method: str) -> _Deco:
        """Replaces a method; original(...) runs the old one."""
    @staticmethod
    def wrap_call(target: type, method: str, call: object) -> _Deco:
        """Replaces one call inside a method; original(...) makes it."""
    @staticmethod
    def modify_return(target: type, method: str) -> _Deco:
        """Changes what a method returns: def f(self, result)"""
    @staticmethod
    def modify_value(target: type, method: str, call: object) -> _Deco:
        """Changes the result of one call inside a method: def f(self, value)"""

def python(f: _t.Callable[_P, _R]) -> _t.Callable[_P, Task[_R]]:
    """The function runs in real Python, where any package can be imported. Use `await` to get its result."""

