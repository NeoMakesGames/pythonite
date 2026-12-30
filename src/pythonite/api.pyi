class Food:
    """How filling a food is: Food(8, 0.9, always_edible=True)"""
    def __init__(self, nutrition: int = 4, saturation: float = 0.6, always_edible: bool = False) -> None: ...

class long(int):
    """A 64-bit whole number. Normal int values go up to about 2 billion."""

type saved[T] = T
"""A field that is saved with the world: count: saved[int] = 0"""

class SimpleItem(Item):
    @overload
    def __call__[C: type](self, f: C) -> C: ...
    @overload
    def __call__(self, f: Callable[..., Any]) -> Self: ...
    on_use: _Deco
    """@ITEM.on_use  def f(player, world, stack, hand)"""
    on_use_block: _Deco
    """@ITEM.on_use_block  def f(player, world, stack, hand, pos, side)"""
    on_use_entity: _Deco
    """@ITEM.on_use_entity  def f(player, world, stack, hand, target)"""
    on_hit: _Deco
    """@ITEM.on_hit  def f(attacker, world, stack, target)"""
    on_tick: _Deco
    """@ITEM.on_tick  def f(holder, world, stack, slot): every tick while it is carried"""
    on_eat: _Deco
    """@ITEM.on_eat  def f(player, world, stack)"""
    on_mine: _Deco
    """@ITEM.on_mine  def f(player, world, stack, pos, state)"""

class SimpleBlock(Block):
    @overload
    def __call__[C: type](self, f: C) -> C: ...
    @overload
    def __call__(self, f: Callable[..., Any]) -> Self: ...
    on_use: _Deco
    """@BLOCK.on_use  def f(player, world, pos, state, side)"""
    on_step: _Deco
    """@BLOCK.on_step  def f(entity, world, pos, state)"""
    on_touch: _Deco
    """@BLOCK.on_touch  def f(entity, world, pos, state): for blocks with solid=False"""
    on_place: _Deco
    """@BLOCK.on_place  def f(player, world, pos, state)"""
    on_break: _Deco
    """@BLOCK.on_break  def f(player, world, pos, state)"""
    on_tick: _Deco
    """@BLOCK.on_tick  def f(world, pos, state): runs after world.schedule_tick(pos, BLOCK, ticks)"""
    on_random_tick: _Deco
    """@BLOCK.on_random_tick  def f(world, pos, state): now and then, like crops"""
    on_neighbor_change: _Deco
    """@BLOCK.on_neighbor_change  def f(world, pos, state)"""
    on_shot: _Deco
    """@BLOCK.on_shot  def f(projectile, world, pos, state)"""

class Data[T]:
    """A value stored on each player, entity, world, chunk or block entity: MANA[player] = 5"""
    def __getitem__(self, target: object) -> T: ...
    def __setitem__(self, target: object, value: T) -> None: ...
    def reset(self, target: object) -> None: ...

class _On:
    """@mod.on.player_join and the other events; @mod.on(SomeFabricEvent.EVENT) for any other one."""
    def __call__(self, event: object) -> _Deco: ...
#EVENTS#

type _Ingredient = Item | Block | str
type _Text = str | Text

class Mod:
    """Your mod. Write `mod = Mod()` near the top of main.py."""
    def __init__(self, id: str = ...) -> None: ...

    on: _On

    # things you make by calling
    def item(self, id: str = ..., *, name: str = ..., texture: str = ..., model: str = ..., color: int = ..., max_count: int = 64, food: Food | int = ..., durability: int = ..., rarity: Literal["common", "uncommon", "rare", "epic"] = "common", fireproof: bool = False, enchantability: int = ..., glint: bool = False, cooldown: float = ..., tooltip: _Text | list[_Text] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleItem:
        """A new item. Also a decorator: @mod.item() above a function that runs on right-click, or above a class that extends Item."""
    def food(self, id: str = ..., *, food: Food | int = 4, name: str = ..., texture: str = ..., max_count: int = 64, tooltip: _Text | list[_Text] = ..., rarity: str = ..., tags: list[str] = ..., tab: str = ...) -> SimpleItem:
        """Something to eat. food is the number of half drumsticks, or Food(...)."""
    def sword(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 3, speed: float = -2.4, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def pickaxe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1, speed: float = -2.8, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def axe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def shovel(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 1.5, speed: float = -3.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def hoe(self, id: str = ..., *, material: ToolMaterial | str = ..., damage: float = 0, speed: float = -1.0, name: str = ..., texture: str = ..., tooltip: _Text | list[_Text] = ..., glint: bool = False, rarity: str = ..., fireproof: bool = False, tab: str = ...) -> SimpleItem: ...
    def tool_material(self, id: str = ..., *, durability: int = 1000, speed: float = 8, damage: float = 3, enchantability: int = 12, mines_like: Literal["wood", "stone", "copper", "iron", "gold", "diamond", "netherite"] = "diamond", repair: _Ingredient = ...) -> ToolMaterial:
        """What tools are made of. Pass it as material=."""
    def armor(self, id: str = ..., *, defense: list[int] = [3, 8, 6, 3], durability: int = 33, toughness: float = 0, knockback_resistance: float = 0, enchantability: int = 10, repair: _Ingredient = ..., name: str = ..., color: int = ..., tab: str = ...) -> tuple[SimpleItem, SimpleItem, SimpleItem, SimpleItem]:
        """Four pieces: HELMET, CHEST, LEGS, BOOTS = mod.armor("ruby", defense=[3, 8, 6, 3])"""
    def block(self, id: str = ..., *, name: str = ..., texture: str | dict[str, str] = ..., model: str = ..., color: int = ..., hardness: float = 1.5, resistance: float = ..., tool: Literal["pickaxe", "axe", "shovel", "hoe"] = ..., level: Literal["stone", "iron", "diamond"] = ..., needs_tool: bool = ..., light: int = 0, sound: Literal[#SOUNDS#] = "stone", transparent: bool = False, solid: bool = True, drops: _Ingredient | None = ..., drop_count: int = 1, entity: type[BlockEntity] = ..., tags: list[str] = ..., tab: str = ...) -> SimpleBlock:
        """A new block, with its item. Also a decorator: @mod.block() above a function that runs on right-click, or above a class that extends Block."""
    def ore(self, block: _Ingredient, *, size: int = 8, per_chunk: int = 8, y: tuple[int, int] = (-64, 32), where: Literal["overworld", "nether", "end"] = "overworld") -> None:
        """Makes a block appear underground in new chunks."""
    def shaped(self, result: _Ingredient, pattern: list[str], key: dict[str, _Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe with a shape: mod.shaped(SWORD, ["r", "r", "s"], {"r": RUBY, "s": "stick"})"""
    def shapeless(self, result: _Ingredient, ingredients: list[_Ingredient], *, count: int = 1, id: str = ...) -> None:
        """A crafting recipe where the order does not matter."""
    def smelt(self, ingredient: _Ingredient, result: _Ingredient, *, seconds: float = 10, xp: float = 0.1, blasting: bool = False, id: str = ...) -> None:
        """A furnace recipe; blasting=True adds the blast furnace too."""
    def loot(self, table: str, item: _Ingredient, *, chance: float = 1, count: int = 1) -> None:
        """Adds an item to a loot table of the game, such as "chests/simple_dungeon" or "entities/zombie"."""
    def tag(self, id: str, values: list[_Ingredient] = [], *, kind: Literal["item", "block", "entity_type"] = "item") -> TagKey:
        """A named group. Test it with stack.is_(TAG) or state.is_(TAG)."""
    def tab(self, id: str = ..., *, name: str = ..., icon: _Ingredient = ...) -> str:
        """A creative tab. Put things in it with tab="its id"."""
    def sound(self, id: str = ..., *, files: list[str] = ..., subtitle: str = ...) -> Sound:
        """A sound from sounds/<name>.ogg. Play it with world.sound(SOUND, pos)."""
    @overload
    def data[T](self, id: str, default: T, *, saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]: ...
    @overload
    def data[T](self, id: str, default: T = ..., *, type: type[T], saved: bool = True, synced: bool = False, keep_on_death: bool = True) -> Data[T]:
        """A value stored on every player, entity, world, chunk or block entity."""
    def id(self, path: str) -> Identifier:
        """mod.id("ruby") is the id "yourmod:ruby"."""

    # decorators
    def command(self, name: str = ..., *, permission: Literal["everyone", "moderator", "op", "admin", "owner"] = "everyone") -> _Deco:
        """A chat command. The function's parameters become its arguments, and returned text is the answer."""
    def every(self, seconds: float = ..., *, ticks: int = ..., client: bool = False) -> _Deco:
        """Runs a function again and again."""
    def effect(self, id: str = ..., *, name: str = ..., kind: Literal["beneficial", "harmful", "neutral"] = "neutral", color: int = ..., every: float = 1) -> _Deco:
        """A potion effect; the function (entity, level) runs while it lasts."""
    def entity(self, id: str = ..., *, name: str = ..., texture: str = ..., health: float = ..., speed: float = ..., damage: float = ..., armor: float = ..., follow_range: float = ..., knockback_resistance: float = ..., size: tuple[float, float] = (0.6, 1.8), category: str = ..., fireproof: bool = False, spawn_egg: bool = True, color: int = ..., spawns_in: Literal["overworld", "nether", "end"] = ..., spawn_weight: int = 20, group: tuple[int, int] = (1, 3), tab: str = ...) -> _Deco:
        """A creature. Goes on a class that extends Monster, Zombie, Animal, Pig..."""
    def key(self, key: str, *, name: str = ..., hold: bool = False) -> _Deco:
        """Runs a function (player) on the player's own computer when a key is pressed."""
    def hud(self, f: _F) -> _F:
        """Draws on the screen every frame: def f(gui, player)"""
    def server_call[**P](self, f: Callable[Concatenate[Any, P], Any]) -> Callable[P, None]:
        """Called on the player's computer, runs on the server: def f(player, ...)"""
    def client_call(self, f: _F) -> _F:
        """Called on the server, runs on that player's computer: def f(player, ...)"""
    def config(self, c: type) -> Any:
        """Settings that players can change in config/yourmod.json."""
    def test(self, f: Any = ..., *, seconds: float = 5) -> Any:
        """A test that runs inside the game with `pythonite test`: def f(test)"""

class mixin:
    """Runs a function inside one of the game's own methods: @mixin(Creeper, "tick", at="tail")"""
    def __init__(self, target: type, method: str, at: Literal["head", "tail", "return"] = "head") -> None: ...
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

def python[**P, R](f: Callable[P, R]) -> Callable[P, Task[R]]:
    """The function runs in real Python, where any package can be imported. Use `await` to get its result."""

