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
import net.minecraft.sounds
Sound: _t.TypeAlias = net.minecraft.sounds.SoundEvent
from net.minecraft.world.item import Items as Items
from net.minecraft.world.level.block import Blocks as Blocks
import com.mojang.serialization
import java.lang
import java.util.concurrent
import net.minecraft.client
import net.minecraft.client.gui.screens
import net.minecraft.client.renderer.blockentity
import net.minecraft.client.renderer.entity
import net.minecraft.core
import net.minecraft.gametest.framework
import net.minecraft.network.chat
import net.minecraft.server
import net.minecraft.server.level
import net.minecraft.world
import net.minecraft.world.entity
import net.minecraft.world.entity.player
import net.minecraft.world.inventory
import net.minecraft.world.level
import net.minecraft.world.level.block.entity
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

class Data(_t.Generic[T]):
    """A value stored on each player, entity, world, chunk or block entity: MANA[player] = 5"""
    def __getitem__(self, target: object) -> T: ...
    def __setitem__(self, target: object, value: T) -> None: ...
    def reset(self, target: object) -> None: ...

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
    def block(self, id: str = ..., *, name: str = ..., texture: str | dict[str, str] = ..., model: str = ..., color: int = ..., hardness: float = 1.5, resistance: float = ..., tool: _t.Literal["pickaxe", "axe", "shovel", "hoe"] = ..., level: _t.Literal["stone", "iron", "diamond"] = ..., needs_tool: bool = ..., light: int = 0, sound: _t.Literal["stone", "wood", "grass", "gravel", "metal", "glass", "wool", "sand", "snow", "slime", "amethyst", "deepslate", "netherite"] = "stone", transparent: bool = False, solid: bool = True, drops: _Ingredient | None = ..., drop_count: int = 1, entity: type[BlockEntity] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleBlock:
        """A new block, with its item. Also a decorator: @mod.block() above a function that runs on right-click, or above a class that extends Block."""
    def ore(self, block: _Ingredient, *, size: int = 8, per_chunk: int = 8, y: tuple[int, int] = (-64, 32), where: _t.Literal["overworld", "nether", "end"] = "overworld") -> None:
        """Makes a block appear underground in new chunks."""
    def shaped(self, result: _Ingredient, pattern: list[str], key: dict[str, _Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe with a shape: mod.shaped(SWORD, ["r", "r", "s"], {"r": RUBY, "s": "stick"})"""
    def shapeless(self, result: _Ingredient, ingredients: list[_Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe where the order does not matter."""
    def smelt(self, ingredient: _Ingredient, result: _Ingredient, *, seconds: float = 10, xp: float = 0.1, blasting: bool = False, id: str = ...) -> None:
        """A furnace recipe; blasting=True adds the blast furnace too."""
    def loot(self, table: str, item: _Ingredient, *, chance: float = 1, count: int = 1) -> None:
        """Adds an item to a loot table of the game, such as "chests/simple_dungeon" or "entities/zombie"."""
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
    def entity(self, id: str = ..., *, name: str = ..., texture: str = ..., health: float = ..., speed: float = ..., damage: float = ..., armor: float = ..., follow_range: float = ..., knockback_resistance: float = ..., size: tuple[float, float] = (0.6, 1.8), category: str = ..., fireproof: bool = False, spawn_egg: bool = True, color: int = ..., spawns_in: _t.Literal["overworld", "nether", "end"] = ..., spawn_weight: int = 20, group: tuple[int, int] = (1, 3), tab: str = ...) -> _Deco:
        """A creature. Goes on a class that extends Monster, Zombie, Animal, Pig..."""
    def key(self, key: str, *, name: str = ..., hold: bool = False) -> _Deco:
        """Runs a function (player) on the player's own computer when a key is pressed."""
    def hud(self, f: _F) -> _F:
        """Draws on the screen every frame: def f(gui, player)"""
    def server_call(self, f: _t.Callable[_t.Concatenate[_t.Any, _P], _t.Any]) -> _t.Callable[_P, None]:
        """Called on the player's computer, runs on the server: def f(player, ...)"""
    def client_call(self, f: _F) -> _F:
        """Called on the server, runs on that player's computer: def f(player, ...)"""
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
    def open(self, player: net.minecraft.world.entity.player.Player, title: _t.Union[net.minecraft.network.chat.Component, str]) -> None: ...
    def set_changed(self) -> None: ...
    def still_valid(self, p: net.minecraft.world.entity.player.Player) -> bool: ...
    def own(self, e: net.minecraft.world.level.block.entity.BlockEntity) -> None: ...
    def load(self, from_: Storage) -> None: ...
    def spill(self, l: net.minecraft.world.level.Level, p: _t.Union[net.minecraft.core.BlockPos, net.minecraft.world.phys.Vec3, net.minecraft.world.entity.Entity, tuple[float, float, float]]) -> None: ...
def sleep(seconds: float) -> Task[None]: ...
def ticks(n: int) -> Task[None]: ...
def background(work: _t.Callable[[], T]) -> Task[T]: ...
def after(seconds: float, r: _t.Callable[[], object]) -> None: ...
def server() -> net.minecraft.server.MinecraftServer: ...
@_t.overload
def clamp(v: float, lo: float, hi: float) -> float: ...
@_t.overload
def clamp(v: int, lo: int, hi: int) -> int: ...
def open_screen(s: net.minecraft.client.gui.screens.Screen) -> None: ...
def close_screen() -> None: ...
def minecraft() -> net.minecraft.client.Minecraft: ...
def entity_renderer(type: _t.Union[net.minecraft.world.entity.EntityType[T], _ids.EntityId], renderer: _t.Union[net.minecraft.client.renderer.entity.EntityRendererProvider, _t.Callable[[net.minecraft.client.renderer.entity.EntityRendererProvider.Context], net.minecraft.client.renderer.entity.EntityRenderer[T, _t.Any]]]) -> None: ...
def block_entity_renderer(type: net.minecraft.world.level.block.entity.BlockEntityType[T], renderer: _t.Union[net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider, _t.Callable[[net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider.Context], net.minecraft.client.renderer.blockentity.BlockEntityRenderer[T, S]]]) -> None: ...
def menu_screen(type: net.minecraft.world.inventory.MenuType[M], screen: _t.Union[net.minecraft.client.gui.screens.MenuScreens.ScreenConstructor, _t.Callable[[M, net.minecraft.world.entity.player.Inventory, net.minecraft.network.chat.Component], U]]) -> None: ...
def test_player(t: net.minecraft.gametest.framework.GameTestHelper) -> net.minecraft.server.level.ServerPlayer: ...
