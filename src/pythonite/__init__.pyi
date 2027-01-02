import typing as _t
import builtins as _b
from pythonite import ids as _ids
from net.minecraft.world.entity.player import Player as Player
from net.minecraft.server.level import ServerPlayer as ServerPlayer
import net.minecraft.world.level
World: _t.TypeAlias = net.minecraft.world.level.Level
import net.minecraft.server.level
ServerWorld: _t.TypeAlias = net.minecraft.server.level.ServerLevel
from net.minecraft.world.entity import Entity as Entity
from net.minecraft.world.entity import LivingEntity as LivingEntity
from net.minecraft.world.entity import Mob as Mob
from net.minecraft.world.entity import EntityType as EntityType
from net.minecraft.world.item import Item as Item
from net.minecraft.world.item import ItemStack as ItemStack
from net.minecraft.world.level.block import Block as Block
from net.minecraft.world.level.block.state import BlockState as BlockState
from net.minecraft.world.level.block.entity import BlockEntity as BlockEntity
from net.minecraft.core import BlockPos as BlockPos
from net.minecraft.world.phys import Vec3 as Vec3
from net.minecraft.core import Direction as Direction
import net.minecraft.network.chat
Text: _t.TypeAlias = net.minecraft.network.chat.Component
from net.minecraft.resources import Identifier as Identifier
from net.minecraft.resources import ResourceKey as ResourceKey
from net.minecraft.world.level.biome import Biome as Biome
from net.minecraft.world.level.levelgen.placement import PlacedFeature as PlacedFeature
from net.minecraft.world.level.levelgen.structure import Structure as Structure
import net.minecraft.server
Server: _t.TypeAlias = net.minecraft.server.MinecraftServer
from net.minecraft.client.gui.screens import Screen as Screen
import net.minecraft.client.gui
Gui: _t.TypeAlias = net.minecraft.client.gui.GuiGraphicsExtractor
import net.minecraft.gametest.framework
Test: _t.TypeAlias = net.minecraft.gametest.framework.GameTestHelper
import net.minecraft.commands
CommandSource: _t.TypeAlias = net.minecraft.commands.CommandSourceStack
from net.minecraft.world.damagesource import DamageSource as DamageSource
from net.minecraft.world.entity.projectile import Projectile as Projectile
import net.minecraft.sounds
Sound: _t.TypeAlias = net.minecraft.sounds.SoundEvent
from net.minecraft.world.item import Items as Items
from net.minecraft.world.level.block import Blocks as Blocks
import com.mojang.serialization
import java.lang
import java.util.concurrent
import net.minecraft.advancements
import net.minecraft.client
import net.minecraft.client.gui.screens
import net.minecraft.client.renderer.blockentity
import net.minecraft.client.renderer.entity
import net.minecraft.core
import net.minecraft.core.particles
import net.minecraft.gametest.framework
import net.minecraft.network.chat
import net.minecraft.resources
import net.minecraft.server
import net.minecraft.server.level
import net.minecraft.world
import net.minecraft.world.entity
import net.minecraft.world.entity.player
import net.minecraft.world.inventory
import net.minecraft.world.item
import net.minecraft.world.level
import net.minecraft.world.level.biome
import net.minecraft.world.level.block
import net.minecraft.world.level.block.entity
import net.minecraft.world.level.block.state
import net.minecraft.world.phys
M = _t.TypeVar("M")
R = _t.TypeVar("R")
S = _t.TypeVar("S")
T = _t.TypeVar("T")
T_ = _t.TypeVar("T_")
U = _t.TypeVar("U")
MINECRAFT: str
"""The version this jar is made for. Decided while building: if MINECRAFT >= "26.4":"""

class Food:
    """How filling a food is: Food(8, 0.9, always_edible=True)"""
    def __init__(self, nutrition: int = 4, saturation: float = 0.6, always_edible: bool = False) -> None:
        """How filling a food is.

        Args:
            nutrition: how many half drumsticks it fills
            saturation: how long it keeps the player from getting hungry. Bread has 0.6 and golden carrots 1.2.
            always_edible: True means it can be eaten with a full food bar
        """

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
    """@ITEM.on_use  def f(player: Player, world: World, stack: ItemStack, hand: InteractionHand)"""
    on_use_block: _Deco
    """@ITEM.on_use_block  def f(player: Player, world: World, stack: ItemStack, hand: InteractionHand, pos: BlockPos, side: Direction)"""
    on_use_entity: _Deco
    """@ITEM.on_use_entity  def f(player: Player, world: World, stack: ItemStack, hand: InteractionHand, target: LivingEntity)"""
    on_hit: _Deco
    """@ITEM.on_hit  def f(attacker: LivingEntity, world: World, stack: ItemStack, target: LivingEntity)"""
    on_tick: _Deco
    """@ITEM.on_tick  def f(holder: Entity, world: World, stack: ItemStack, slot: EquipmentSlot): every tick while it is carried"""
    on_eat: _Deco
    """@ITEM.on_eat  def f(player: Player, world: World, stack: ItemStack)"""
    on_mine: _Deco
    """@ITEM.on_mine  def f(player: Player, world: World, stack: ItemStack, pos: BlockPos, state: BlockState)"""

class SimpleBlock(Block):
    @_t.overload
    def __call__(self, f: _C) -> _C: ...
    @_t.overload
    def __call__(self, f: _t.Callable[..., _t.Any]) -> _t.Self: ...
    on_use: _Deco
    """@BLOCK.on_use  def f(player: Player, world: World, pos: BlockPos, state: BlockState, side: Direction)"""
    on_step: _Deco
    """@BLOCK.on_step  def f(entity: Entity, world: World, pos: BlockPos, state: BlockState)"""
    on_touch: _Deco
    """@BLOCK.on_touch  def f(entity: Entity, world: World, pos: BlockPos, state: BlockState): for blocks with solid=False"""
    on_place: _Deco
    """@BLOCK.on_place  def f(player: Player, world: World, pos: BlockPos, state: BlockState)"""
    on_break: _Deco
    """@BLOCK.on_break  def f(player: Player, world: World, pos: BlockPos, state: BlockState)"""
    on_tick: _Deco
    """@BLOCK.on_tick  def f(world: World, pos: BlockPos, state: BlockState): runs after world.schedule_tick(pos, BLOCK, ticks)"""
    on_random_tick: _Deco
    """@BLOCK.on_random_tick  def f(world: World, pos: BlockPos, state: BlockState): now and then, like crops"""
    on_neighbor_change: _Deco
    """@BLOCK.on_neighbor_change  def f(world: World, pos: BlockPos, state: BlockState)"""
    on_shot: _Deco
    """@BLOCK.on_shot  def f(projectile: Projectile, world: World, pos: BlockPos, state: BlockState)"""

from net.minecraft.core import Holder as _Holder
from net.minecraft.world.item.enchantment import Enchantment as _Enchantment
from net.minecraft.world.item.alchemy import Potion as _Potion

class SimpleLiquid(Block):
    """What mod.liquid makes."""
    on_touch: _Deco
    """@LIQUID.on_touch  def f(entity: Entity, world: World, pos: BlockPos, state: BlockState): every tick, for everything in it"""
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
    """@NAME.on_hit  def f(attacker: LivingEntity, world: World, stack: ItemStack, target: LivingEntity, level: int)"""
    on_hurt: _Deco
    """@NAME.on_hurt  def f(entity: LivingEntity, world: World, stack: ItemStack, source: DamageSource, attacker: Entity, amount: float, level: int): after the wearer took damage"""
    on_kill: _Deco
    """@NAME.on_kill  def f(attacker: LivingEntity, world: World, stack: ItemStack, target: LivingEntity, level: int)"""
    on_mine: _Deco
    """@NAME.on_mine  def f(player: Player, world: World, stack: ItemStack, pos: BlockPos, state: BlockState, level: int)"""
    on_tick: _Deco
    """@NAME.on_tick  def f(entity: LivingEntity, world: World, stack: ItemStack, slot: EquipmentSlot, level: int): while it is held or worn"""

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
    def server_start(self, f: _F) -> _F:
        """def f(server: Server)"""
    def server_stop(self, f: _F) -> _F:
        """def f(server: Server)"""
    def tick(self, f: _F) -> _F:
        """def f(server: Server)"""
    def player_join(self, f: _F) -> _F:
        """def f(player: Player)"""
    def player_leave(self, f: _F) -> _F:
        """def f(player: Player)"""
    def player_respawn(self, f: _F) -> _F:
        """def f(player: Player, old_player: Player)"""
    def player_death(self, f: _F) -> _F:
        """def f(player: Player, source: DamageSource)"""
    def player_change_world(self, f: _F) -> _F:
        """def f(player: Player, world: World, old_world: World)"""
    def entity_death(self, f: _F) -> _F:
        """def f(entity: LivingEntity, source: DamageSource, attacker: Entity)"""
    def entity_hurt(self, f: _F) -> _F:
        """def f(entity: LivingEntity, source: DamageSource, amount: float, attacker: Entity): Before damage; return False to prevent it."""
    def entity_damaged(self, f: _F) -> _F:
        """def f(entity: LivingEntity, source: DamageSource, amount: float, attacker: Entity)"""
    def player_kill(self, f: _F) -> _F:
        """def f(player: Player, target: LivingEntity, world: World)"""
    def chat(self, f: _F) -> _F:
        """def f(player: Player, message: str): Return False to hide the message."""
    def block_break(self, f: _F) -> _F:
        """def f(player: Player, world: World, pos: BlockPos, state: BlockState): Before a block breaks; return False to prevent it."""
    def block_broken(self, f: _F) -> _F:
        """def f(player: Player, world: World, pos: BlockPos, state: BlockState)"""
    def use_block(self, f: _F) -> _F:
        """def f(player: Player, world: World, pos: BlockPos, side: Direction, hand: InteractionHand): Right-clicking a block; return False to stop it."""
    def use_item(self, f: _F) -> _F:
        """def f(player: Player, world: World, stack: ItemStack, hand: InteractionHand)"""
    def use_entity(self, f: _F) -> _F:
        """def f(player: Player, world: World, target: Entity, hand: InteractionHand)"""
    def attack_entity(self, f: _F) -> _F:
        """def f(player: Player, world: World, target: Entity)"""
    def entity_load(self, f: _F) -> _F:
        """def f(entity: Entity, world: World): An entity enters the world: spawned, or loaded with its chunk."""
    def sleep(self, f: _F) -> _F:
        """def f(entity: LivingEntity, pos: BlockPos)"""
    def wake_up(self, f: _F) -> _F:
        """def f(entity: LivingEntity, pos: BlockPos)"""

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
        """A new item. Also a decorator: @mod.item() above a function that runs on right-click, or above a class that extends Item.

        Args:
            id: Its id, such as "ruby". Above a function or class it is the name of that. Don't change it after people have worlds with your mod.
            name: what players see; made from the id if you leave it out
            texture: a picture in textures/ without .png, normally the id; or one of the game, such as "minecraft:item/stick"
            model: the id of a model of yours in resources/, instead of the flat picture
            color: color of the stand-in picture while you have no texture, such as 0xFF0000
            max_count: how many fit in one slot, from 1 to 99
            food: makes it something to eat: how many half drumsticks it fills, or Food(...)
            durability: how often it can be used before it breaks
            rarity: the color of its name
            fireproof: True means it doesn't burn in lava
            enchantability: how good its enchantments are. Iron has 14 and gold 22.
            glint: True means it shines like an enchanted item
            cooldown: seconds before the player can use it again
            tooltip: gray text under its name; a list for several lines
            tags: groups of the game that it belongs to, such as ["beacon_payment_items"]
            tab: the creative tab: the id of one of yours, or "minecraft:combat"

        ```python
        RUBY = mod.item("ruby", rarity="rare")
        ```
        """
    def food(self, id: str = ..., *, food: Food | int = 4, name: str = ..., texture: str = ..., max_count: int = 64, tooltip: _Text | list[_Text] = ..., rarity: str = ..., tags: list[str] = ..., tab: str = ...) -> SimpleItem:
        """Something to eat.

        Args:
            id: its id, such as "pie"
            food: how many half drumsticks it fills, or Food(...)
            name: what players see; made from the id if you leave it out
            texture: a picture in textures/ without .png, normally the id
            max_count: how many fit in one slot, from 1 to 99
            tooltip: gray text under its name; a list for several lines
        """
    def sword(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 3, speed: float = -2.4, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem:
        """A sword.

        Args:
            id: its id, such as "ruby_sword"
            material: what it is made of: one from mod.tool_material, or "wood", "stone", "copper", "iron", "gold", "diamond", "netherite"
            damage: added to the damage of its material, in half hearts
            speed: how fast it hits: -2.4 is 1.6 hits a second. Nearer to 0 is faster.
        """
    def pickaxe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1, speed: float = -2.8, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem:
        """A pickaxe.

        Args:
            id: its id, such as "ruby_pickaxe"
            material: what it is made of: one from mod.tool_material, or a name such as "iron"
            damage: added to the damage of its material, in half hearts
            speed: how fast it hits: -2.8 is 1.2 hits a second. How fast it digs comes from the material.
        """
    def axe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem:
        """An axe.

        Args:
            id: its id, such as "ruby_axe"
            material: what it is made of: one from mod.tool_material, or a name such as "iron"
            damage: added to the damage of its material, in half hearts
            speed: how fast it hits: -3.0 is one hit a second. How fast it chops comes from the material.
        """
    def shovel(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1.5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem:
        """A shovel, which also makes paths.

        Args:
            id: its id, such as "ruby_shovel"
            material: what it is made of: one from mod.tool_material, or a name such as "iron"
            damage: added to the damage of its material, in half hearts
            speed: how fast it hits: -3.0 is one hit a second. How fast it digs comes from the material.
        """
    def hoe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 0, speed: float = -1.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem:
        """A hoe.

        Args:
            id: its id, such as "ruby_hoe"
            material: what it is made of: one from mod.tool_material, or a name such as "iron"
            damage: added to the damage of its material, in half hearts
            speed: how fast it hits: -1.0 is three hits a second
        """
    def tool_material(self, id: str = ..., *, durability: int = 1000, speed: float = 8, damage: float = 3, enchantability: int = 12, mines_like: _t.Literal["wood", "stone", "copper", "iron", "gold", "diamond", "netherite"] = "diamond", repair: _Ingredient = ...) -> ToolMaterial:
        """What tools are made of. Pass it as material=.

        Args:
            id: its id, such as "ruby"
            durability: how often a tool can be used. Iron has 250 and diamond 1561.
            speed: how fast it digs. Iron has 6 and diamond 8.
            damage: how much its tools hurt more, in half hearts. Iron has 2 and diamond 3.
            enchantability: how good the enchantments are. Iron has 14 and gold 22.
            mines_like: it can dig what tools of this material can dig
            repair: the item that repairs it in an anvil
        """
    def armor(self, id: str = ..., *, defense: list[int] = [3, 8, 6, 3], durability: int = 33, toughness: float = 0, knockback_resistance: float = 0, enchantability: int = 10, repair: _Ingredient = ..., name: str = ..., color: int = ..., tab: str = ...) -> tuple[SimpleItem, SimpleItem, SimpleItem, SimpleItem]:
        """Four pieces: HELMET, CHEST, LEGS, BOOTS = mod.armor("ruby", defense=[3, 8, 6, 3])

        Args:
            id: the start of the ids: "ruby" makes ruby_helmet, ruby_chestplate and so on
            defense: armor points of the helmet, chestplate, leggings and boots. Diamond has [3, 8, 6, 3].
            durability: how long it lasts. Iron has 15 and diamond 33.
            toughness: protects better against strong hits. Diamond has 2.
            knockback_resistance: from 0 to 1 for each piece. Netherite has 0.1.
            enchantability: how good the enchantments are. Iron has 9 and diamond 10.
            repair: the item that repairs it in an anvil
            color: color of the stand-in pictures while you have no textures
        """
    def block(self, id: str = ..., *, name: str = ..., texture: str | dict[str, str] = ..., model: str = ..., color: int = ..., hardness: float = 1.5, resistance: float = ..., tool: _t.Literal["pickaxe", "axe", "shovel", "hoe"] = ..., level: _t.Literal["stone", "iron", "diamond"] = ..., needs_tool: bool = ..., light: int = 0, sound: _t.Literal["stone", "wood", "grass", "gravel", "metal", "glass", "wool", "sand", "snow", "slime", "amethyst", "deepslate", "netherite"] = "stone", transparent: bool = False, solid: bool = True, drops: _Ingredient | None = ..., drop_count: int = 1, entity: type[BlockEntity] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleBlock:
        """A new block, with its item. Also a decorator: @mod.block() above a function that runs on right-click, or above a class that extends Block.

        Args:
            id: its id, such as "ruby_block". Above a function or class it is the name of that.
            name: what players see; made from the id if you leave it out
            texture: a picture in textures/ without .png, normally the id; or one for each side: {"side": ..., "top": ..., "bottom": ...}
            model: the id of a model of yours in resources/, instead of a cube
            color: color of the stand-in picture while you have no texture
            hardness: How long it takes to break. Stone is 1.5, obsidian 50, and -1 can't be broken.
            resistance: how strong it is against explosions; normally the same as hardness. Stone has 6.
            tool: the tool that breaks it fast
            level: the weakest tool that gets the drop
            needs_tool: True means it drops nothing without the right tool
            light: how much it shines, from 0 to 15. A torch has 14.
            sound: how it sounds when you walk on it or break it
            transparent: True for pictures with parts to see through
            solid: False lets things walk through it
            drops: what it drops instead of itself; None for nothing
            drop_count: how many it drops
            entity: your BlockEntity class, when each block has to remember something
            tags: groups of the game that it belongs to, such as ["logs"]
            tab: the creative tab: the id of one of yours, or "minecraft:building_blocks"
        """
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
        """Makes a block appear underground in new chunks.

        Args:
            block: the block to put there
            size: about how many blocks are together
            per_chunk: how many groups there are in each chunk (16 x 16 blocks)
            y: the lowest and the highest place
            where: "overworld", "nether" or "end"
        """
    def biome(self, id: str = ..., *, like: str = "plains", sky: str | int = ..., fog: str | int = ..., water: str | int = ..., grass: str | int = ..., leaves: str | int = ..., terrain: _t.Literal["flat", "plains", "hills", "mountains", "plateau", "dunes", "ocean"] | _t.Callable[[Column], None] = ..., layers: list[_Ingredient | tuple[_Ingredient, int]] = ..., ores: list[_Ingredient | tuple[_Ingredient, int] | tuple[_Ingredient, int, tuple[int, int]]] = ..., decorations: list[ResourceKey[PlacedFeature] | str] = ..., structures: list[ResourceKey[Structure]] = ..., vegetation: bool = True, mobs: bool = True) -> ResourceKey[Biome]:
        """A biome of your own: one of the game's with other colors. Use it with mod.dimension(biome=RUBY_GROVE).

        Args:
            id: Its id, such as "ruby_grove"; made from the variable if you leave it out
            like: the biome of the game it starts from, such as "forest": its trees, plants, animals and sounds
            sky: color of the sky, such as "#ff8800"
            fog: color of the far distance
            water: color of water
            grass: color of grass
            leaves: color of leaves; some trees keep their own
            terrain: the shape of this biome's land: flat, plains, hills, mountains, plateau, dunes or ocean; or your own function, def land(column)
            layers: its ground from the surface down: [("sand", 3), ("sandstone", 5), "stone"]; the last one, without a number, is everything below
            ores: blocks in veins that only this biome has: a block, (block, veins per chunk) or (block, veins per chunk, (low, high))
            decorations: what grows here: what you made with mod.scatter, or names of the game's such as "patch_pumpkin"
            structures: buildings that turn up here, made with mod.structure
            vegetation: False, and the trees and plants of like= stay away
            mobs: False, and no animals or monsters appear by themselves

        ```python
        RUBY_GROVE = mod.biome(like="cherry_grove", grass="#d0364a")
        ```
        """
    def dimension(self, id: str = ..., *, terrain: _t.Literal["normal", "amplified", "large_biomes", "islands", "caves", "nether", "end", "flat", "void"] | _t.Callable[[Column], None] = "normal", biome: str | ResourceKey[Biome] | list[str | ResourceKey[Biome]] = ..., layers: list[tuple[_Ingredient, int]] = ..., layout: _t.Literal["archipelago", "continents"] | _t.Callable[[Place], None] = ..., island_size: int = ..., biome_size: int = 200, blend: int = 24, sea: int = 63, time: _t.Literal["day", "noon", "sunset", "night", "midnight"] = ..., sky: str | int = ..., fog: str | int = ..., clouds: str | int | bool = ..., light: float = ..., scale: float = ..., mobs: bool = True) -> ResourceKey[World]:
        """A world of your own, with its own sky, land and biomes. Take a player there with player.go_to(RUBY_WORLD).

        Args:
            id: Its id, such as "ruby_world"; made from the variable if you leave it out
            terrain: the shape of the land: normal, amplified, large_biomes, islands, caves, nether, end, flat or void; or your own function, def land(column)
            biome: one biome, such as "desert", or a list of them; a normal world has all of the overworld's without it
            layers: for a flat world, from the bottom: [("bedrock", 1), ("sand", 3)]
            layout: where the land and the sea are, for biomes that shape their own land: "archipelago", "continents" or your own function, def layout(place)
            island_size: how wide an island or a continent of a ready-made layout is, in blocks
            biome_size: about how many blocks across a patch of one biome is
            blend: how many blocks around are mixed where biomes meet; 0 for sharp borders
            sea: the height of the water, where there is a layout
            time: stops the sun at day, noon, sunset, night or midnight
            sky: color of the sky, such as "#ff8800", or a picture of your own in textures/sky/, twice as wide as tall, such as "stars"
            fog: color of the far distance; the sky's color if you leave it out
            clouds: color of the clouds, or False for none
            light: how bright dark places are, from 0 to 1
            scale: one block here is this many blocks in the overworld; the nether has 8
            mobs: False, and no animals or monsters appear by themselves

        ```python
        RUBY_WORLD = mod.dimension("ruby_world", biome="cherry_grove", sky="#ff6a6a")
        ```
        """
    def plant(self, id: str = ..., *, texture: str = ..., on: _Ingredient | list[_Ingredient] = ..., drops: _Ingredient | None = ..., drop_count: int = 1, light: int = ..., color: int = ..., tab: str = "main", name: str = ..., tags: list[str] = ...) -> Block:
        """A flower, mushroom or small bush. Players walk through it, and it needs ground under it.

        Args:
            id: Its id, such as "ruby_flower"; made from the variable if you leave it out
            texture: a picture in textures/block/ without .png, normally the id
            on: the ground it stays on: a block or "#tag", or a list; dirt and grass if you leave it out
            drops: what it drops instead of itself; None for nothing
            drop_count: how many it drops
            light: how much it shines, from 0 to 15
            color: color of the stand-in picture while you have no texture
            tab: the creative tab
            name: what players see; made from the id if you leave it out
            tags: groups of the game that it belongs to, such as ["flowers"]

        ```python
        RUBY_FLOWER = mod.plant()
        ```
        """
    def scatter(self, block: _Ingredient, *, every: int = 4, size: int = 24, on: _Ingredient | list[_Ingredient] = ..., where: _Where = ..., y: tuple[int, int] = ..., id: str = ...) -> ResourceKey[PlacedFeature]:
        """Patches of a block over the ground of new land, such as your flowers.

        Args:
            block: the block to scatter
            every: one patch in about this many chunks; 1 is every chunk
            size: up to how many blocks a patch has
            on: the ground a patch may use: a block or "#tag", or a list
            where: "overworld", "nether", "end", a biome, your dimension, or a list of them; the overworld if no biome lists it
            y: the lowest and the highest place, for under a roof
            id: its id; the block's id plus "_patch" if you leave it out

        ```python
        FLOWERS = mod.scatter(RUBY_FLOWER, every=2, size=40)
        ```
        """
    def structure(self, id: str = ..., *, loot: str = ..., spacing: int = 24, where: _Where = ..., y: tuple[int, int] = ..., layers: list[list[str]] = ..., key: dict[str, _Ingredient] = ...) -> ResourceKey[Structure]:
        """A building that turns up in new land. Build it in the game, save it with a structure block and copy the file to structures/<id>.nbt.

        Args:
            id: its id, and the name of the file; made from the variable if you leave it out
            loot: what its chests and barrels hold, as one of the game's loot tables
            spacing: one in each square of about this many chunks
            where: "overworld", "nether", "end", a biome, your dimension, or a list of them; the overworld if no biome lists it
            y: the lowest and the highest place; on the ground if you leave it out
            layers: instead of a file, its layers from the bottom, each a list of rows of text; a dot is air, a space keeps what was there
            key: the block of each letter in layers

        ```python
        SHRINE = mod.structure("ruby_shrine", loot="chests/simple_dungeon", where="overworld")
        ```
        """
    def portal(self, to: ResourceKey[World] | str, *, frame: _Ingredient, light: _Ingredient = "flint_and_steel", shape: list[str] = ..., key: dict[str, _Ingredient] = ..., flat: bool = False, color: str | int = ..., id: str = ..., name: str = ...) -> None:
        """A portal to a dimension. Players build the frame, light it and walk in; in the dimension it leads back to the overworld.

        Args:
            to: your dimension, "nether" or "end"
            frame: the block the frame is built of
            light: the item that lights it when used on the frame
            shape: the frame as rows of text, top first: # the frame block, a dot where the portal is, a space for anything. Without it, any upright rectangle like the nether's
            key: other letters in shape, such as {"G": Blocks.GLOWSTONE}
            flat: True, and the shape lies on the ground, as the end's portal does
            color: color of the portal, such as "#ff2040"
            id: its id; made from the dimension's if you leave it out
            name: what players see

        ```python
        mod.portal(RUBY_WORLD, frame=RUBY_BLOCK)
        ```
        """
    def shaped(self, result: _Ingredient, pattern: list[str], key: dict[str, _Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe with a shape.

        Args:
            result: what you get
            pattern: one text for each row, with one letter for each item and a space for an empty place
            key: what each letter means
            count: how many you get
            id: a name for the recipe, if there are several for the same item

        ```python
        mod.shaped(SWORD, ["r", "r", "s"], {"r": RUBY, "s": "stick"})
        ```
        """
    def shapeless(self, result: _Ingredient, ingredients: list[_Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe where the order doesn't matter.

        Args:
            result: what you get
            ingredients: what goes in; write an item twice if two are needed
            count: how many you get
            id: a name for the recipe, if there are several for the same item
        """
    def smelt(self, ingredient: _Ingredient, result: _Ingredient, *, seconds: float = 10, xp: float = 0.1, blasting: bool = False, id: str = ...) -> None:
        """A furnace recipe.

        Args:
            ingredient: what goes in
            result: what comes out
            seconds: how long it takes. Normal is 10.
            xp: how much experience each one gives
            blasting: True means it also works in a blast furnace, twice as fast
            id: a name for the recipe, if there are several for the same item
        """
    def trade(self, villager: _Villager, wants: _Price | list[_Price], gives: _Price, *, level: int = 1, rare: bool = False,
              uses: int | None = None, xp: int | None = None, discount: float = 0.05, id: str | None = None) -> None:
        """Something a villager or the wandering trader buys or sells: mod.trade("farmer", wants=(Items.EMERALD, 3), gives=RUBY). A villager picks 2 of the trades of each level.

        Args:
            villager: a job such as "farmer" or "librarian", or "wandering_trader"
            wants: the price: an item, (item, how many), or a list of two of these
            gives: what the player gets: an item or (item, how many)
            level: how far the villager must be, from 1 (novice) to 5 (master)
            rare: only for the wandering trader: True puts it among the few special things
            uses: how often it can be traded before the villager has to restock
            xp: how much the villager learns from it
            discount: how much a good reputation lowers the price
            id: a name for the trade, used in the file the game reads
        """
    def loot(self, table: str, item: _Ingredient, *, chance: float = 1, count: int = 1) -> None:
        """Adds an item to what the game already drops or hides in chests.

        Args:
            table: which one, such as "chests/simple_dungeon", "entities/zombie" or "blocks/grass_block"
            item: what to add
            chance: how often it is there, from 0 to 1
            count: how many
        """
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
        """A named group. Test it with stack.is_(TAG) or state.is_(TAG).

        Args:
            id: its id, such as "gems"
            values: what is in it
            kind: "item", "block" or "entity_type"
        """
    def tab(self, id: str = ..., *, name: str = ..., icon: _Ingredient = ...) -> str:
        """A creative tab. Put things in it with tab="its id".

        Args:
            id: its id
            name: what players see
            icon: the item on the tab
        """
    def sound(self, id: str = ..., *, files: list[str] = ..., subtitle: str = ...) -> Sound:
        """A sound from sounds/<name>.ogg. Play it with world.sound(SOUND, pos).

        Args:
            id: its id, and the name of the file
            files: several files, to play one at random
            subtitle: text for players who can't hear it
        """
    @_t.overload
    def data(self, id: str, default: T, *, saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]:
        """A value stored on every player, entity, world, chunk or block entity: MANA[player] = 5

        Args:
            id: a name for it; it is saved under this name
            default: the value where none was stored
            saved: False forgets it when the world is closed
            synced: True means the player's own computer knows it too, for drawing it on the screen
            keep_on_death: False forgets it when the player dies
        """
    @_t.overload
    def data(self, id: str, default: T = ..., *, type: type[T], saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]:
        """A value stored on every player, entity, world, chunk or block entity: MANA[player] = 5

        Args:
            id: a name for it; it is saved under this name
            default: the value where none was stored
            type: what kind of value it is, when there is no default
            saved: False forgets it when the world is closed
            synced: True means the player's own computer knows it too, for drawing it on the screen
            keep_on_death: False forgets it when the player dies
        """
    def id(self, path: str) -> Identifier:
        """mod.id("ruby") is the id "yourmod:ruby".

        Args:
            path: the part after the colon
        """

    # decorators
    def command(self, name: str = ..., *, permission: _t.Literal["everyone", "moderator", "op", "admin", "owner"] = "everyone") -> _Deco:
        """A chat command. The function's parameters become its arguments, and returned text is the answer.

        Args:
            name: what to type after the slash, normally the function's name. It can have several words: "home set".
            permission: who may use it
        """
    def every(self, seconds: float = ..., *, ticks: int = ..., client: bool = False) -> _Deco:
        """Runs a function again and again.

        Args:
            seconds: how long to wait in between
            ticks: the same in ticks (20 are one second); use one of the two
            client: True runs it on each player's own computer instead of the server
        """
    def effect(self, id: str = ..., *, name: str = ..., kind: _t.Literal["beneficial", "harmful", "neutral"] = "neutral", color: int = ..., every: float = 1) -> _Deco:
        """A potion effect; the function (entity, level) runs while it lasts.

        Args:
            id: its id, normally the function's name
            name: what players see
            kind: decides the color of its name and where it is shown
            color: color of its particles and of the stand-in picture
            every: how many seconds are between two runs of the function
        """
    def potion(self, effect: str | object, *, reagent: _Ingredient, base: str | SimplePotion = "awkward", seconds: float = 180, level: int = 1, longer: bool = True, stronger: bool = True, id: str = ..., name: str = ...) -> SimplePotion:
        """A potion of an effect, brewed in a brewing stand. Redstone makes it longer, glowstone dust stronger, gunpowder a splash potion and dragon's breath a lingering one.

        Args:
            effect: your own @mod.effect, or one of the game's such as "glowing"
            reagent: what goes in the top of the brewing stand, such as "emerald" or an item of your own
            base: the potion in the bottles below: "awkward", "water" or a potion of your own
            seconds: how long the effect lasts when drunk
            level: how strong: 1 is the normal strength
            longer: False means redstone does nothing to it
            stronger: False means glowstone dust does nothing to it
            id: its id, normally the name of the variable or of the effect
            name: what comes after "Potion of", normally the name of the effect
        """
    def enchantment(self, id: str = ..., *, on: _Ingredient | str | list[_Ingredient | str], name: str = ..., max_level: int = 1, weight: int = 5, treasure: bool = False, curse: bool = False, excludes: list[object] = ..., damage: float = ..., protection: float = ..., attributes: dict[str, float] = ..., every: float = 1, slot: _t.Literal["mainhand", "offhand", "hand", "head", "chest", "legs", "feet", "armor", "any"] = ...) -> SimpleEnchantment:
        """An enchantment of your own. Also a decorator: @mod.enchantment(on="sword") above a function that runs on every hit.

        Args:
            id: its id, normally the function's or variable's name
            on: what it can go on, such as "sword", "axe", "bow", "boots", "armor", "anything", an item, or a list
            name: what players see
            max_level: the highest level
            weight: how often it comes up; Sharpness has 10, Mending 2
            treasure: True means it is not in the enchanting table, only in loot and from librarians
            curse: True means it is a curse
            excludes: enchantments it can't be together with, such as ["sharpness"]
            damage: extra damage for each level
            protection: less damage taken for each level; one point is 4%
            attributes: more of an attribute for each level, such as {"max_health": 4}
            every: how many seconds are between two runs of on_tick
            slot: where it has to be to work, if `on` doesn't say it

        ```python
        @mod.enchantment(on="sword", max_level=3)
        ```
        """
    def entity(self, id: str = ..., *, name: str = ..., texture: str = ..., health: float = ..., speed: float = ..., damage: float = ..., armor: float = ..., follow_range: float = ..., knockback_resistance: float = ..., size: tuple[float, float] = (0.6, 1.8), category: str = ..., model: str = ..., gravity: float = ..., item: _Ingredient = ..., fireproof: bool = False, save: bool = True, spawn_egg: bool = True, color: int = ..., spawns_in: _t.Literal["overworld", "nether", "end"] = ..., spawn_weight: int = 20, group: tuple[int, int] = (1, 3), tab: str = ..., boss_bar: _t.Literal["pink", "blue", "red", "green", "yellow", "purple", "white"] = ..., goals: list[_t.Literal["swim", "flee_players", "melee", "wander", "watch_players", "look_around", "fight_back", "target_players"] | _Goal[...]] = ...) -> _Deco:
        """A creature, above a class that extends Monster, Zombie, Animal, Pig... Or something else in the world, above a class that extends Entity and has def draw(self, pen).

        Args:
            id: its id, normally the name of the class
            name: what players see
            texture: a picture in textures/, painted like the one of its parent
            health: in half hearts. Players and zombies have 20.
            speed: how fast it walks. Zombies have 0.23 and wolves 0.3.
            damage: how much its hits hurt, in half hearts
            armor: armor points, like armor on a player
            follow_range: how far it sees its target, in blocks
            knockback_resistance: from 0 to 1, where 1 can't be pushed
            size: how wide and how tall it is, in blocks
            category: decides how many there can be, such as "monster" or "creature"
            fireproof: True means fire and lava don't hurt it
            save: False means it is gone when the world is loaded again. For short effects.
            spawn_egg: False means there is no egg for it
            color: color of the egg
            spawns_in: makes it appear by itself in that dimension
            spawn_weight: how often, compared with others. Zombies have 95 and endermen 10.
            group: the fewest and the most that appear together
            tab: the creative tab of the egg
            goals: ready-made things it does, such as ["swim", "wander", "look_around"]. Your own you write with @mod.goal.
        """
    def key(self, key: str, *, name: str = ..., hold: bool = False) -> _Deco:
        """Runs a function (player) on the player's own computer when a key is pressed.

        Args:
            key: the key at first, such as "G", "F5" or "SPACE". Players can change it.
            name: what it is called in the settings
            hold: True runs it in every tick while the key is held
        """
    @_t.overload
    def container(self, f: _t.Callable[..., object], /) -> _Container:
        """A window with slots, text, bars and buttons. The function runs on both sides; buttons do their work on the server, and shift-click works by itself.

        ```python
        @mod.container(title="Crusher")
        ```
        """
    @_t.overload
    def container(self, *, title: str = ...) -> _ContainerDeco:
        """A window with slots, text, bars and buttons. The function runs on both sides; buttons do their work on the server, and shift-click works by itself.

        Args:
            title: what the top of the window says; made from the function's name if you leave it out

        ```python
        @mod.container(title="Crusher")
        ```
        """
    def hud(self, f: _F) -> _F:
        """Draws on the screen in every frame: def f(gui, player)"""
    def server_call(self, f: _t.Callable[_t.Concatenate[_t.Any, _P], _t.Any]) -> _t.Callable[_P, None]:
        """Called on the player's computer, runs on the server: def f(player, ...)"""
    def client_call(self, f: _F) -> _F:
        """Called on the server, runs on that player's computer: def f(player, ...)"""
    @_t.overload
    def goal(self, f: _t.Callable[_G, _t.Any]) -> _Goal[_G]:
        """Something creatures do: above a function that takes the creature, or above a method of a creature's class. A def happens at once, and an async def goes on until it returns.

        ```python
        self.goal_selector.add_goal(2, shout(self))
        ```
        """
    @_t.overload
    def goal(self, priority: int = 2, *, when: _t.Callable[..., object] = ..., cooldown: float = 0, moves: bool = True, mobs: list[_ids.EntityId] = ...) -> _GoalDeco:
        """Something creatures do: above a function that takes the creature, or above a method of a creature's class. A def happens at once, and an async def goes on until it returns.

        Args:
            priority: Smaller is more important. melee is 3 and wander is 6.
            when: it starts only while this is True: a lambda that gets the creature, or the name of a function or method
            cooldown: seconds after it ends before it can start again
            moves: False means that an async goal leaves walking and looking to the other goals
            mobs: every creature of these kinds has the goal, such as ["zombie", "cow"]. For a function, not a method.

        ```python
        self.goal_selector.add_goal(2, shout(self))
        ```
        """
    def config(self, c: type) -> _t.Any:
        """Settings that players can change in config/yourmod.json. Goes above a class with values."""
    def test(self, f: _t.Any = ..., *, seconds: float = 5) -> _t.Any:
        """A test that runs inside the game with `pythonite test`: def f(test)

        Args:
            seconds: how long it may take before it has failed
        """

class mixin:
    """Runs a function inside one of the game's own methods: @mixin(Creeper, "tick", at="tail")"""
    def __init__(self, target: type, method: str, at: _t.Literal["head", "tail", "return"] = "head") -> None:
        """Runs a function inside one of the game's own methods.

        Args:
            target: the class of the game to change
            method: the name of its method
            at: "head" runs before it, "tail" at its end, and "return" at every place where it returns

        ```python
        @mixin(Creeper, "tick", at="tail")
        ```
        """
    def __call__(self, f: _F) -> _F: ...
    @staticmethod
    def wrap_method(target: type, method: str) -> _Deco:
        """Replaces one of the game's own methods; original(...) runs the old one.

        Args:
            target: the class of the game to change
            method: the name of its method

        ```python
        @mixin.wrap_method(Creeper, "explode_creeper")
        def quiet(self, original):
            self.discard()
        ```
        """
    @staticmethod
    def wrap_call(target: type, method: str, call: object) -> _Deco:
        """Replaces one call inside a method; original(...) makes it.

        Args:
            target: the class of the game to change
            method: the name of the method that the call is in
            call: which call, such as LivingEntity.jump_from_ground
        """
    @staticmethod
    def modify_return(target: type, method: str) -> _Deco:
        """Changes what a method returns: def f(self, result)

        Args:
            target: the class of the game to change
            method: the name of its method
        """
    @staticmethod
    def modify_value(target: type, method: str, call: object) -> _Deco:
        """Changes the result of one call inside a method: def f(self, value)

        Args:
            target: the class of the game to change
            method: the name of the method that the call is in
            call: which call, such as LivingEntity.jump_from_ground
        """

def python(f: _t.Callable[_P, _R]) -> _t.Callable[_P, Task[_R]]:
    """The function runs in real Python, where any package can be imported. Use `await` to get its result."""

class Task(_t.Generic[T]):
    future: java.util.concurrent.CompletableFuture[T]
    def __init__(self, owner: net.minecraft.world.entity.Entity) -> None: ...
    def finish(self, value: T) -> None: ...
    def fail(self, t: java.lang.Throwable) -> None: ...
    def done(self) -> bool: ...
    def cancel(self) -> None: ...
    def step(self, body: _t.Callable[[], object]) -> None: ...
    @_t.overload
    def await_(self, f: java.util.concurrent.CompletableFuture[R], then: _t.Callable[[R], object]) -> None: ...
    @_t.overload
    def await_(self, t: Task[R], then: _t.Callable[[R], object]) -> None: ...
    @staticmethod
    def sleep(seconds: float) -> Task[None]: ...
    @staticmethod
    def ticks(n: int) -> Task[None]: ...
    @staticmethod
    def background(work: _t.Callable[[], T_]) -> Task[T_]: ...
    def __await__(self) -> _t.Generator[_t.Any, _t.Any, T]: ...
class Storage(net.minecraft.world.SimpleContainer):
    CODEC: _t.ClassVar[com.mojang.serialization.Codec[Storage]]
    def __init__(self, slots: int) -> None: ...
    def open(self, player: net.minecraft.world.entity.player.Player, title: _t.Union[net.minecraft.network.chat.Component, str]) -> None:
        """
        Args:
            title: text, with its colors
        """
    def set_changed(self) -> None:
        """Its own version of SimpleContainer.set_changed. Used by SimpleContainerMixin.fabric_redirectChanged, clear_content and 11 more."""
    def still_valid(self, p: net.minecraft.world.entity.player.Player) -> bool:
        """Its own version of SimpleContainer.still_valid. Used by PlayerEnderChestContainer.still_valid."""
    def own(self, e: net.minecraft.world.level.block.entity.BlockEntity) -> None: ...
    def load(self, from_: Storage) -> None: ...
    def spill(self, l: net.minecraft.world.level.Level, p: _t.Union[net.minecraft.core.BlockPos, net.minecraft.world.phys.Vec3, net.minecraft.world.entity.Entity, tuple[float, float, float]]) -> None:
        """
        Args:
            l: a world
            p: the place of a block, such as BlockPos(10, 64, -5)
        """
class Menu:
    player: net.minecraft.world.entity.player.Player
    """Who has it open."""
    target: net.minecraft.world.level.block.entity.BlockEntity
    """The block entity it was opened for, or None."""
    def slot(self, items: net.minecraft.world.Container, index: int, x: int, y: int, output: bool = False, only: _t.Union[net.minecraft.world.level.ItemLike, _ids.ItemId] = None) -> None:
        """A slot that shows one place of a Storage.

        Args:
            items: something with slots for items, such as a chest
            index: which place, counted from 0
            x: pixels from the window's left edge
            y: pixels from the window's top edge
            output: True means players can only take from it
            only: the one kind of item it accepts

        ```python
        menu.slot(box.items, 0, 44, 30, only=Items.COAL)
        ```
        """
    def slots(self, items: net.minecraft.world.Container, x: int, y: int, first: int = 0, count: int = -1, columns: int = 9, output: bool = False, only: _t.Union[net.minecraft.world.level.ItemLike, _ids.ItemId] = None) -> None:
        """A grid of slots, row by row.

        Args:
            items: something with slots for items, such as a chest
            first: the place in the Storage that comes first
            count: how many; -1 takes all from first on
            columns: how many are next to each other
            output: True means players can only take from them
            only: a kind of item or block, such as Items.STICK

        ```python
        menu.slots(box.items, 8, 20, columns=5)
        ```
        """
    def text(self, text: _t.Union[net.minecraft.network.chat.Component, str], x: int, y: int, color: int = 0x404040) -> None:
        """Writes text. It can change while the window is open.

        Args:
            text: text, with its colors
            color: 0xRRGGBB
        """
    def bar(self, amount: float, x: int, y: int, width: int = 60, height: int = 6, color: int = 0x3FA34D) -> None:
        """A bar that is filled by amount.

        Args:
            amount: from 0 (empty) to 1 (full)
            color: 0xRRGGBB
        """
    def button(self, text: _t.Union[net.minecraft.network.chat.Component, str], x: int, y: int, width: int = 50, height: int = 18, enabled: bool = True) -> bool:
        """A button. True when the player has just pressed it, which happens on the server.

        Args:
            text: text, with its colors
            enabled: False greys it out and it can't be pressed

        ```python
        if menu.button("Start", 118, 52): box.running = True
        ```
        """
class Pen:
    """Draws in the world. Write def draw(self, pen) in an entity, a projectile, a creature with a model or a block entity. It runs for every picture on the screen, so everything moves smoothly."""
    age: float
    """Ticks, with decimals between two ticks. For an entity it counts from when it appears in your game, for a block it is the world's game time. Use it to move and turn things."""
    def __init__(self) -> None: ...
    def move(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Pen:
        """A pen that is somewhere else. This one stays where it is.

        Args:
            x: how many blocks to the side; east (+) and west (-) if the pen isn't turned
            y: how many blocks up (+) or down (-)
            z: how many blocks forward; south (+) and north (-) if the pen isn't turned

        ```python
        pen.move(y=2).glow(1)
        ```
        """
    def turn(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Pen:
        """A pen that is turned. Everything it draws and every move after it turns too.

        Args:
            x: tilts it, in degrees
            y: turns it around like a carousel, in degrees
            z: rolls it to the side, in degrees

        ```python
        pen.turn(y=pen.age * 3).move(x=2).item(Items.DIAMOND)
        ```
        """
    def facing(self) -> Pen: ...
    def scale(self, size: float) -> Pen:
        """A pen that draws everything bigger or smaller.

        Args:
            size: 2 is twice as big
        """
    def flat(self, picture: str, size: float, spin: float = 0.0, color: int = 0xFFFFFF, light: float = 1.0) -> None:
        """A shining picture that lies flat, such as a magic circle.

        Args:
            picture: a file in textures/ without .png, such as "magic/star". Use white with see-through parts.
            size: from the middle to the edge, in blocks
            spin: how far it is turned, in degrees
            color: such as 0xFF0000 for red. White parts of the picture get this color.
            light: how bright, from 0 (invisible) to 1
        """
    def band(self, picture: str, size: float, height: float, spin: float = 0.0, color: int = 0xFFFFFF, light: float = 1.0, times: int = 2) -> None:
        """A shining picture that goes around like a crown.

        Args:
            picture: a file in textures/ without .png, such as "magic/runes"
            size: from the middle to the edge, in blocks
            height: in blocks
            spin: how far it is turned, in degrees
            color: such as 0xFF0000 for red
            light: how bright, from 0 (invisible) to 1
            times: how often the picture is repeated around it
        """
    def beam(self, height: float, size: float, color: int = 0xFFFFFF, light: float = 1.0) -> None:
        """A beam of light that goes up.

        Args:
            height: in blocks
            size: from the middle to the edge, in blocks
            color: such as 0xFF0000 for red
            light: how bright, from 0 (invisible) to 1
        """
    def glow(self, size: float, color: int = 0xFFFFFF, light: float = 1.0) -> None:
        """A soft ball of light.

        Args:
            size: from the middle to the edge, in blocks
            color: such as 0xFF0000 for red
            light: how bright, from 0 (invisible) to 1
        """
    def fire(self, size: float, height: float, color: int = 0xFF6A1A, light: float = 1.0) -> None:
        """Flames that go up. For a tail behind something, turn the pen first.

        Args:
            size: from the middle to the edge, in blocks
            height: in blocks
            color: of the outer flames, such as 0x4488FF for blue
            light: how bright, from 0 (invisible) to 1
        """
    def item(self, item: _t.Union[net.minecraft.world.item.ItemStack, net.minecraft.world.item.Item, _ids.ItemId], size: float = 1.0, bright: bool = False) -> None:
        """The model of an item or a block, also of your own from models/.

        Args:
            item: an item, a block or an id
            size: 1 is as big as a block
            bright: True means it shines in the dark
        """
    def model(self, name: str, animation: str = "", time: float = -1.0, size: float = 1.0, bright: bool = False, color: int = 0xFFFFFF) -> None: ...
    def particles(self, particle: _t.Union[net.minecraft.core.particles.ParticleOptions, _ids.ParticleId], count: int = 1, spread: float = 0.5, speed: float = 0.0) -> None:
        """Shows particles where the pen is, in each tick. They stay behind when it moves on, which makes a trail.

        Args:
            particle: such as "flame" or ParticleTypes.HEART
            count: how many in each tick
            spread: how far around, in blocks
            speed: how fast they fly away
        """
    def shake(self, power: float) -> None:
        """Shakes the view of players who are near. Call it as long as it should shake.

        Args:
            power: 1 is a little and 6 a lot
        """
    def flash(self, color: int = 0xFFFFFF, light: float = 1.0) -> None:
        """Colors the whole screen of players who are near.

        Args:
            color: such as 0xFFFFFF for white
            light: how strong, from 0 to 1
        """
class Column:
    """One column of a dimension's land, every block from bottom to top at one x and z. Write def land(column) and pass it as terrain= to mod.dimension."""
    x: int
    z: int
    bottom: int
    top: int
    def set(self, y: int, block: _t.Union[net.minecraft.world.level.block.state.BlockState, net.minecraft.world.level.block.Block, _ids.BlockId]) -> None:
        """Puts a block at a height. Heights below bottom or above top are ignored.

        Args:
            y: the height
            block: a block, such as "stone" or Blocks.STONE
        """
    def fill(self, low: int, high: int, block: _t.Union[net.minecraft.world.level.block.state.BlockState, net.minecraft.world.level.block.Block, _ids.BlockId]) -> None:
        """Puts a block at every height from low to high, both included.

        Args:
            low: the first height
            high: the last height
            block: a block, such as "stone" or Blocks.STONE
        """
    def get(self, y: int) -> net.minecraft.world.level.block.state.BlockState:
        """The block that is at a height now.

        Args:
            y: the height
        """
    def noise(self, scale: float = 64.0, octaves: int = 3, layer: int = 0) -> float:
        """A number from -1 to 1 that changes smoothly from column to column, for hills. Mostly it is near 0.

        Args:
            scale: about how many blocks wide a hill is
            octaves: how many sizes of bumps are added together
            layer: another number gives another, unrelated pattern
        """
    def noise_at(self, y: int, scale: float = 32.0, layer: int = 0) -> float:
        """Like noise, but it changes with the height too, for caves and floating land.

        Args:
            y: the height
            scale: about how many blocks wide the shapes are
            layer: another number gives another, unrelated pattern
        """
    def random(self) -> float:
        """A number from 0 to 1, new each time you ask, and the same again when the world is made again."""
class Place:
    """One place of a dimension's layout. Write def layout(place) and pass it as layout= to mod.dimension: it says how high the ground is in general, and may choose the biome."""
    x: int
    z: int
    height: float
    biome: net.minecraft.resources.ResourceKey[net.minecraft.world.level.biome.Biome]
    def noise(self, scale: float = 256.0, octaves: int = 3, layer: int = 0) -> float:
        """A number from -1 to 1 that changes smoothly from place to place.

        Args:
            scale: about how many blocks wide the shapes are
            octaves: how many sizes of bumps are added together
            layer: another number gives another, unrelated pattern
        """
    def nearest(self, spacing: float, layer: int = 0) -> float:
        """How many blocks to the nearest of the points scattered about spacing blocks apart, such as the middles of islands.

        Args:
            spacing: about how many blocks from one point to the next
            layer: another number gives other points
        """
    def random(self) -> float:
        """A number from 0 to 1, new each time you ask, and the same again when the world is made again."""
class Advancement:
    id: net.minecraft.resources.Identifier
    on_earned: _t.Any
    @staticmethod
    def of(name: str) -> Advancement: ...
    def give(self, player: net.minecraft.world.entity.player.Player) -> None: ...
    def take(self, player: net.minecraft.world.entity.player.Player) -> None: ...
    def has(self, player: net.minecraft.world.entity.player.Player) -> bool: ...
    @staticmethod
    def earned(holder: net.minecraft.advancements.AdvancementHolder, player: net.minecraft.server.level.ServerPlayer) -> None:
        """
        Args:
            player: the player, on the server
        """
def sleep(seconds: float) -> Task[None]:
    """Waits without stopping the game: await sleep(2)

    Args:
        seconds: how long
    """
def ticks(n: int) -> Task[None]:
    """Waits without stopping the game: await ticks(10)

    Args:
        n: how many ticks; 20 are one second
    """
def background(work: _t.Callable[[], T]) -> Task[T]:
    """Runs slow work next to the game, and waits for its result: await background(lambda: load())

    Args:
        work: a function without parameters. Don't touch the world in it.
    """
def after(seconds: float, r: _t.Callable[[], object]) -> None:
    """Runs a function once, later.

    Args:
        seconds: how long to wait
        r: a function without parameters

    ```python
    after(3, lambda: player.tell("Boom"))
    ```
    """
def server() -> net.minecraft.server.MinecraftServer:
    """The running server, or None in the main menu and on a player's computer that joined another one."""
@_t.overload
def clamp(v: float, lo: float, hi: float) -> float:
    """The number, but not smaller or bigger than allowed.

    Args:
        v: the number
        lo: the smallest that is allowed
        hi: the biggest that is allowed
    """
@_t.overload
def clamp(v: int, lo: int, hi: int) -> int:
    """The number, but not smaller or bigger than allowed.

    Args:
        v: the number
        lo: the smallest that is allowed
        hi: the biggest that is allowed
    """
def open_screen(s: net.minecraft.client.gui.screens.Screen) -> None:
    """Shows a screen of yours on this player's computer. Only for client code.

    Args:
        s: such as MyScreen()
    """
def close_screen() -> None:
    """Closes the screen that is open. Only for client code."""
def minecraft() -> net.minecraft.client.Minecraft:
    """The game on this player's own computer. Only for client code."""
def entity_renderer(type: _t.Union[net.minecraft.world.entity.EntityType[T], _ids.EntityId], renderer: _t.Union[net.minecraft.client.renderer.entity.EntityRendererProvider, _t.Callable[[net.minecraft.client.renderer.entity.EntityRendererProvider.Context], net.minecraft.client.renderer.entity.EntityRenderer[T, _t.Any]]]) -> None:
    """Says how your creature is drawn.

    Args:
        type: your creature
        renderer: the class that draws it
    """
def block_entity_renderer(type: net.minecraft.world.level.block.entity.BlockEntityType[T], renderer: _t.Union[net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider, _t.Callable[[net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider.Context], net.minecraft.client.renderer.blockentity.BlockEntityRenderer[T, S]]]) -> None:
    """Says how your block entity is drawn.

    Args:
        type: your block entity
        renderer: the class that draws it
    """
def menu_screen(type: net.minecraft.world.inventory.MenuType[M], screen: _t.Union[net.minecraft.client.gui.screens.MenuScreens.ScreenConstructor, _t.Callable[[M, net.minecraft.world.entity.player.Inventory, net.minecraft.network.chat.Component], U]]) -> None:
    """Says which screen belongs to a container.

    Args:
        type: your MenuType
        screen: the class of the screen
    """
def test_player(t: net.minecraft.gametest.framework.GameTestHelper) -> net.minecraft.server.level.ServerPlayer:
    """A player for a test, standing in the test area.

    Args:
        t: the test that you were given
    """
