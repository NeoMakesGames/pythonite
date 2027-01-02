from pythonite import *
from net.minecraft.world.item.alchemy import PotionContents, Potions
from net.minecraft.world.level.block.entity import BrewingStandBlockEntity
from net.minecraft.world.item import Items
from net.minecraft.world.entity.monster import Monster, Creeper
from net.minecraft.world.entity import PathfinderMob
from net.minecraft.world.entity.animal.pig import Pig
from net.minecraft.world.entity.ai.goal import FloatGoal, MeleeAttackGoal, WaterAvoidingRandomStrollGoal
from net.minecraft.world.entity.ai.goal.target import NearestAttackableTargetGoal
from net.minecraft.world.entity.item import ItemEntity
from net.minecraft.world.item.enchantment import Enchantments
from net.minecraft.world.entity import EquipmentSlot
from net.minecraft.world.entity.projectile.arrow import Arrow
from net.minecraft.tags import EnchantmentTags
from net.minecraft.world.level.block.state.properties import BooleanProperty, BlockStateProperties, SlabType, DoubleBlockHalf
from net.fabricmc.fabric.api.event.lifecycle.v1 import ServerTickEvents
if MINECRAFT >= "26.4":
    from net.minecraft.world.level.block.sounds import BlockSoundSets
else:
    from net.minecraft.world.level.block import SoundType
import client

mod = Mod()

# items
RUBY = mod.item(name="Ruby", rarity="rare", tags=["beacon_payment_items"])
PIE = mod.food("ruby_pie", food=Food(8, 0.9, always_edible=True))
MAT = mod.tool_material("ruby", durability=1500, speed=9, damage=4, repair=RUBY)
SWORD = mod.sword("ruby_sword", material=MAT, damage=3, glint=True)
PICK = mod.pickaxe("ruby_pickaxe", material="diamond")
HELMET, CHEST, LEGS, BOOTS = mod.armor("ruby", defense=[4, 9, 7, 4], toughness=2, repair=RUBY)
mod.tab("magic", name="Magic", icon=RUBY)


# block entity
class CounterEntity(BlockEntity):
    count: saved[int] = 0
    label: saved[str] = "none"
    marks: saved[list[int]] = []
    names: saved[list[str]]
    scores: saved[dict[str, int]]
    nick: saved[str]
    maybe: saved[str | None]
    level_seen: saved[int | None]
    ticks_alive: int = 0

    def tick(self):
        self.ticks_alive += 1

    def add(self, n: int):
        self.count += n
        self.marks.append(n)
        self.set_changed()


COUNTER = mod.block("counter", entity=CounterEntity, tool="pickaxe", sound="metal", tab="magic")
ORE = mod.block("ruby_ore", hardness=3, tool="pickaxe", level="iron", drops=RUBY)
GLASS = mod.block("ruby_glass", transparent=True, light=8, texture={"side": "ruby_glass", "top": "ruby_glass_top"})
CROP = mod.block("moss", texture="minecraft:block/moss_block")
PILE = mod.block("pile", drops=RUBY, drop_count=3)
mod.ore(ORE, size=6, per_chunk=10, y=(-64, 30))
mod.shaped(SWORD, [" r ", " r ", " s "], {"r": RUBY, "s": "stick"})
mod.shapeless(RUBY, [ORE], count=2)
mod.smelt(ORE, RUBY, xp=1.0, blasting=True)
GEMS = mod.tag("gems", [RUBY, Items.DIAMOND])
mod.loot("chests/simple_dungeon", RUBY, chance=0.5)

MANA = mod.data("mana", 100, synced=True)
FRIENDS = mod.data("friends", [], type=list[str])
HOME = mod.data("home", type=BlockPos)
PETS = mod.data("pets", type=list[str])
POINTS = mod.data("points", type=dict[str, int], synced=True)
KILLS = mod.data("kills", type=int, synced=True)
TICKS = mod.data("ticks", type=long)
SPEED = mod.data("speed", type=float)
FLYING = mod.data("flying", type=bool)
TITLE = mod.data("title", type=str)
BEST = mod.data("best", type=int | None)
NOTE = mod.data("note", type=Optional[str])

grown = 0
hurt_log: list[str] = []
timer = 0
raw = 0


@COUNTER.on_use
def counter_used(player, world, pos):
    be = world.get_block_entity(pos)
    if isinstance(be, CounterEntity):
        be.add(2)
        player.actionbar(f"Count: {be.count}")


@CROP.on_random_tick
def grow(world, pos):
    global grown
    grown += 1


@SWORD.on_hit
def sword_hit(attacker, target):
    target.add_effect("poison", 5, level=2)
    target.set_on_fire(1)


@PIE.on_eat
def ate(player):
    player.add_effect(bleeding, 10)


@mod.effect(name="Bleeding", kind="harmful", color=0xAA0000, every=0.1)
def bleeding(entity, level):
    entity.damage(1.0 * level)


@mod.block(name="Trampoline", hardness=0.5, sound="wool")
def trampoline(player):
    player.launch(0, 2, 0)


@mod.item(max_count=1)
def staff(player, world, stack):
    if player.sneaking:
        return False
    uses = stack.read("uses", 0) + 1
    stack.write("uses", uses)
    MANA[player] -= 10
    client.show_mana(player, MANA[player])
    return True


@mod.block(hardness=1.0)
class Lamp(Block):
    LIT = BooleanProperty.create("lit")

    def __init__(self, props):
        super().__init__(props)
        self.register_default_state(self.default_block_state().set_value(Lamp.LIT, False))

    def create_block_state_definition(self, builder):
        builder.add(Lamp.LIT)

    def use_without_item(self, state, level, pos, player, hit):
        level.set_block(pos, state.cycle(Lamp.LIT), 3)
        return True

    def get_signal(self, state, level, pos, direction):
        return 15 if state.get_value(Lamp.LIT) else 0

    def is_signal_source(self, state):
        return True


@mod.item(max_count=4)
class Bomb(Item):
    def use(self, level, player, hand):
        if not level.is_client:
            level.explosion(player, power=2, break_blocks=False)
            player.get_item_in_hand(hand).consume(1, player)
        return True

    def is_foil(self, stack):
        return True


@mod.entity(health=30, speed=0.3, damage=4, size=(0.6, 1.4), spawns_in="overworld", color=0x00AA00)
class Goblin(Monster):
    gold: saved[int] = 3
    angry: bool = False

    def register_goals(self):
        self.goal_selector.add_goal(0, FloatGoal(self))
        self.goal_selector.add_goal(2, MeleeAttackGoal(self, 1.2, False))
        self.goal_selector.add_goal(5, WaterAvoidingRandomStrollGoal(self, 1.0))
        self.target_selector.add_goal(1, NearestAttackableTargetGoal(self, Player, True))

    def die(self, source):
        super().die(source)
        self.world.drop(RUBY, self, count=self.gold)


@mod.entity(health=30, damage=4, goals=["swim", "flee_players", "melee", "wander", "watch_players", "look_around", "fight_back", "target_players"])
class Busy(Monster):
    hops: int = 0
    asked: int = 0
    runs: int = 0
    finished: int = 0
    allowed: bool = False
    patrols: int = 0
    stop_patrol: bool = False

    @mod.goal(cooldown=1)
    def hop(self):
        self.hops += 1

    @mod.goal(1, when=lambda me: me.allowed)
    async def count(self):
        self.runs += 1
        await sleep(1)
        self.finished += 1
        self.allowed = False

    @mod.goal(5)
    async def patrol(self):
        self.patrols += 1
        while not self.stop_patrol:
            await ticks(1)

    def was_asked(self):
        return self.asked > 0

    @mod.goal(when=was_asked, moves=False)
    async def answer(self):
        await ticks(1)
        self.asked = 0


SHOUTS: dict[int, int] = {}


def may_shout(mob):
    return mob.tick_count > 2


@mod.goal(cooldown=1, when=may_shout)
def shout(mob):
    SHOUTS[mob.id] = SHOUTS.get(mob.id, 0) + 1


@mod.goal(1, when=lambda mob: mob.no_gravity)
async def float_up(mob: PathfinderMob):
    mob.name = "Floating"
    while mob.no_gravity:
        await ticks(1)
    mob.name = "Down"


@mod.goal(mobs=["mooshroom"], moves=False)
def moo(mob):
    mob.name = "Moo"


@mod.entity(goals=["wander", shout, float_up])
class Crier(Pig):
    pass


@mod.entity(damage=2, goals=[shout])
class OtherCrier(Monster):
    pass


SAID: list[str] = []


@mod.goal(when=lambda mob, word, times: mob.tick_count > 2, cooldown=1)
def say(mob, word: str, times: int = 2):
    for i in range(times):
        SAID.append(word)


@mod.goal(1, when=lambda m: m.no_gravity)
async def rise(mob, title: str = "Up"):
    mob.name = title
    while mob.no_gravity:
        await ticks(1)
    mob.name = "Risen"


@mod.entity(damage=2)
class Talker(Monster):
    def register_goals(self):
        self.goal_selector.add_goal(2, say(self, "hi"))
        self.goal_selector.add_goal(3, say(self, times=1, word="yo"))
        self.goal_selector.add_goal(1, rise(self, title="Flying"))


@mod.test
async def goals_like_minecrafts(test: Test):
    talker = test.world.spawn(Talker, test.at(1, 1, 1))
    await ticks(10)
    assert SAID.count("hi") == 2 and SAID.count("yo") == 1, str(SAID)
    talker.no_gravity = True
    await ticks(6)
    assert talker.name == "Flying", talker.name
    talker.no_gravity = False
    await ticks(6)
    assert talker.name == "Risen", talker.name
    talker.discard()


@mod.test(seconds=10)
async def one_goal_for_many(test: Test):
    a = test.world.spawn(Crier, test.at(1, 1, 1))
    b = test.world.spawn(OtherCrier, test.at(3, 1, 3))
    zombie = test.world.spawn("zombie", test.at(5, 1, 5))
    shout.give(zombie)
    shout.give(zombie)          # twice is still once
    await ticks(30)
    for m in [a, b, zombie]:
        assert SHOUTS.get(m.id, 0) in (1, 2), f"{m.name} {SHOUTS.get(m.id, 0)}"
    shout.take(zombie)
    before = SHOUTS[zombie.id]
    a.no_gravity = True
    await ticks(30)
    assert SHOUTS[zombie.id] == before and SHOUTS[a.id] > 1
    assert a.name == "Floating"
    a.no_gravity = False
    await ticks(5)
    assert a.name == "Down"
    for mob in [a, b, zombie]:
        mob.discard()


@mod.test
async def a_kind_of_the_game_gets_a_goal(test: Test):
    cow = test.world.spawn("mooshroom", test.at(3, 1, 3))
    await ticks(10)
    assert cow.name == "Moo"
    cow.discard()


@mod.entity(goals=["wander", "look_around"])
class Quiet(Pig):
    seen: int = 0

    @mod.goal
    def look(self):
        self.seen += 1


@mod.test(seconds=10)
async def goals_of_your_own(test: Test):
    busy = test.world.spawn(Busy, test.at(3, 1, 3))
    await ticks(70)
    assert 2 <= busy.hops <= 5, f"a cooldown of 1 second: {busy.hops} hops"
    assert busy.runs == 0 and busy.patrols == 1
    busy.asked = 1          # it doesn't walk, so the patrol goes on
    await ticks(10)
    assert busy.asked == 0 and busy.patrols == 1
    busy.allowed = True     # more important: the patrol is dropped
    await ticks(10)
    assert busy.runs == 1 and busy.finished == 0
    await ticks(30)
    assert busy.finished == 1 and busy.runs == 1 and busy.patrols == 2, f"{busy.runs} {busy.finished} {busy.patrols}"
    busy.allowed = True
    await ticks(6)
    busy.kill()             # a dying creature stops what it does
    await ticks(30)
    assert busy.runs == 2 and busy.finished == 1


@mod.test
async def a_pig_takes_goals(test: Test):
    pig = test.world.spawn(Quiet, test.at(3, 1, 3))
    await ticks(10)
    assert pig.seen > 0
    pig.discard()


@mod.entity(health=12)
class RubyPig(Pig):
    def tick(self):
        super().tick()
        if self.tick_count == 5:
            self.name = "Old pig"


@mod.on.entity_hurt
def no_fall(entity, source, amount):
    hurt_log.append(f"{entity.name}:{amount:.0f}")
    if 500 < amount < 5000:
        return False


@mod.on.block_break
def protect(player, world, pos, state):
    if state == GLASS:
        return False
    return True


@mod.on.chat
def chat(player, message):
    if message == "secret":
        return False


@mod.on(ServerTickEvents.END_SERVER_TICK)
def raw_tick(server):
    global raw
    raw += 1


@mod.every(seconds=0.25)
def quarter(server):
    global timer
    timer += 1


@mod.command("game mana")
def mana(player, amount: int = 5, who: Player | None = None):
    MANA[player] += amount
    return f"You have {MANA[player]}"


@mod.command(permission="op")
def fill(source, start: BlockPos, end: BlockPos, block: Block):
    n = 0
    for p in start.box_to(end):
        if source.level.set_block(p, block):
            n += 1
    source.reply(f"Placed {n}")


heard = ""


@mod.command
def every_kind(source, a: int, b: long, c: float, d: bool, e: EntityType, f: Item, g: Identifier, h: str):
    global heard
    heard = f"{a} {b} {c} {d} {e.id} {f == RUBY} {g} {h}"


@mod.server_call
def cast(player, spell: str, power: int, targets: list[int]):
    player.tell(f"{spell} {power} {len(targets)}")


@mod.config
class Config:
    speed: float = 1.5
    greeting = "hi"
    limits: list[int] = [1, 2]


# mixins
@mixin(Creeper, "tick", at="tail")
def creeper_tick(self):
    if self.tick_count == 3:
        self.name = "Boo"


@mixin.modify_return(LivingEntity, "getMaxHealth")
def more_health(self, result):
    if isinstance(self, Creeper):
        return result + 5
    return result


@mixin(Creeper, "ignite")
def no_ignite(self, ci):
    ci.cancel()


@mixin.wrap_method(LivingEntity, "heal")
def heal_twice(self, heal, original):
    original.call([heal * 2 if isinstance(self, Goblin) else heal])


@python
def average(values: list[float], name: str) -> dict[str, float]:
    import statistics
    print("in real python", name)
    return {"mean": statistics.mean(values), "n": len(values)}


@python
def broken(n: int) -> int:
    return 1 // 0


# tests
@mod.test
def blocks(test):
    w = test.world
    p = test.at(1, 2, 1)
    w.set_block(p, COUNTER)
    pl = test_player(test)
    test.use_block(BlockPos(1, 2, 1), pl)
    test.use_block(BlockPos(1, 2, 1), pl)
    be = w.get_block_entity(p)
    assert isinstance(be, CounterEntity)
    assert be.count == 4 and be.marks == [2, 2], f"count {be.count}"
    saved_tag = be.save_with_full_metadata(w.registry_access())
    again = BlockEntity.load_static(p, be.get_block_state(), saved_tag, w.registry_access())
    assert isinstance(again, CounterEntity)
    assert again.count == 4 and again.marks == [2, 2] and again.label == "none"
    # saved lists and dicts without a value start empty, and are loaded again
    assert again.names == [] and again.scores == {}
    assert again.nick == "" and again.maybe is None and again.level_seen is None
    be.names.append("Ann")
    be.scores["Ann"] = 3
    filled = BlockEntity.load_static(p, be.get_block_state(), be.save_with_full_metadata(w.registry_access()), w.registry_access())
    assert isinstance(filled, CounterEntity)
    assert filled.names == ["Ann"] and filled.scores == {"Ann": 3}
    q = test.at(2, 2, 2)
    w.set_block(q, "minecraft:oak_planks")
    assert w.get_block(q) == "minecraft:oak_planks" and w.get_block(q) in (Blocks.STONE, Blocks.OAK_PLANKS)
    w.set_block(q, CROP)
    test.random_tick(BlockPos(2, 2, 2))
    assert grown == 1
    w.set_block(q, Lamp)
    assert w.get_signal(q, "up") == 0
    test.use_block(BlockPos(2, 2, 2), pl)
    assert w.get_signal(q, "up") == 15
    w.set_block(q, GLASS)
    assert w.get_state(q).get_light_emission() == 8


MARBLE_BRICKS = mod.block(tool="pickaxe", level="stone")
M_SLAB, M_STAIRS, M_FENCE, M_WALL, M_DOOR = mod.block_set(MARBLE_BRICKS)
TIMBER = mod.block(tool="axe", sound="wood")
TIMBER_FENCE = mod.fence(TIMBER)
LOCKED_DOOR = mod.door(TIMBER, id="locked_door", needs_redstone=True)
GLOW_SLAB = mod.slab("glowstone")
GLASS_STAIRS = mod.stairs(Blocks.GLASS)


def dropped(test: Test, state: BlockState) -> int:
    pick = ItemStack(Items.DIAMOND_PICKAXE)
    return sum(s.count for s in Block.get_drops(state, test.world, test.at(1, 2, 1), None, None, pick))


@mod.test
def block_sets(test):
    w = test.world
    assert str(M_SLAB.get_name().get_string()) == "Marble Brick Slab", M_SLAB.get_name().get_string()
    # walls and fences join up, with their own kind and with the game's
    w.set_block(test.at(1, 2, 1), M_WALL)
    w.set_block(test.at(2, 2, 1), "cobblestone_wall")
    assert "east=low" in str(w.get_state(test.at(1, 2, 1))), str(w.get_state(test.at(1, 2, 1)))
    w.set_block(test.at(1, 2, 3), TIMBER_FENCE)
    w.set_block(test.at(2, 2, 3), "oak_fence")
    assert "east=true" in str(w.get_state(test.at(1, 2, 3))), str(w.get_state(test.at(1, 2, 3)))
    w.set_block(test.at(1, 2, 5), M_FENCE)      # a stone fence doesn't join a wooden one
    w.set_block(test.at(2, 2, 5), "oak_fence")
    assert "east=false" in str(w.get_state(test.at(1, 2, 5))), str(w.get_state(test.at(1, 2, 5)))
    # what they drop
    for part in [M_SLAB, M_STAIRS, M_FENCE, M_WALL, M_DOOR, GLOW_SLAB, GLASS_STAIRS]:
        assert dropped(test, part.default_block_state()) == 1, str(part)
    double = M_SLAB.default_block_state().set_value(BlockStateProperties.SLAB_TYPE, SlabType.DOUBLE)
    assert dropped(test, double) == 2, "a double slab"
    upper = M_DOOR.default_block_state().set_value(BlockStateProperties.DOUBLE_BLOCK_HALF, DoubleBlockHalf.UPPER)
    assert dropped(test, upper) == 0, "the upper half"
    assert M_SLAB.default_block_state().requires_correct_tool_for_drops()
    assert ItemStack(Items.IRON_PICKAXE).is_correct_tool_for_drops(M_STAIRS.default_block_state())
    assert GLOW_SLAB.default_block_state().get_light_emission() == 15
    # doors open by hand, unless they need redstone
    pl = test_player(test)
    for door, opens in [(M_DOOR, True), (LOCKED_DOOR, False)]:
        w.set_block(test.at(5, 2, 5), door)
        test.use_block(BlockPos(5, 2, 5), pl)
        state = str(w.get_state(test.at(5, 2, 5)))
        assert ("open=true" in state) == opens, state
        w.set_block(test.at(5, 2, 5), "air")
    # recipes
    known = [str(r.id().identifier()) for r in w.server.get_recipe_manager().get_recipes()]
    for name in ["marble_brick_slab", "marble_brick_stairs", "marble_brick_fence", "marble_brick_wall", "marble_brick_door",
                 "marble_brick_slab_from_stonecutting", "timber_fence", "glowstone_slab"]:
        assert f"game:{name}" in known, name
    assert "game:timber_fence_from_stonecutting" not in known


@mod.test
def every_argument(test):
    s = test.world.server
    source = s.create_command_source_stack()
    p = test.at(1, 3, 1)
    s.commands.perform_prefixed_command(source, "every_kind 1 2 3.5 true minecraft:cow game:ruby a:b some words")
    assert heard == "1 2 3.5 True minecraft:cow True a:b some words", heard
    s.commands.perform_prefixed_command(source, f"fill {p.x} {p.y} {p.z} {p.x + 1} {p.y} {p.z} game:pile")
    assert test.world.get_block(p) == PILE and test.world.get_block(p + (1, 0, 0)) == PILE


@mod.test
def drops(test):
    w = test.world
    pick = ItemStack(Items.DIAMOND_PICKAXE)
    found = Block.get_drops(ORE.default_block_state(), w, test.at(1, 1, 1), None, None, pick)
    assert len(found) == 1 and found[0].item == RUBY, str(found)
    pick.enchant(w.registry_access().get_or_throw(Enchantments.SILK_TOUCH), 1)
    found = Block.get_drops(ORE.default_block_state(), w, test.at(1, 1, 1), None, None, pick)
    assert len(found) == 1 and found[0].item == ORE.as_item(), str(found)
    found = Block.get_drops(PILE.default_block_state(), w, test.at(1, 1, 1), None, None, ItemStack(Items.STICK))
    assert sum(s.count for s in found) == 3, str(found)


@mod.test
async def items(test):
    p = test_player(test)
    test.use_item(p, staff)
    assert p.held_item.read("uses", 0) == 1 and MANA[p] == 90
    test.use_item(p, Bomb)
    assert SWORD.id == "game:ruby_sword"
    z = test.world.spawn("minecraft:cow", p.pos + (1, 0, 0))
    SWORD.hurt_enemy(ItemStack(SWORD), z, p)
    assert z.has_effect("minecraft:poison") and z.is_on_fire()
    p.add_effect("speed", 5)
    cow = test.world.spawn("cow", p.pos + (0, 0, 1))
    cow.add_effect(bleeding, 5)
    h = cow.health
    await sleep(1)
    assert cow.health < h, "bleeding should hurt"
    assert p.take(RUBY) == False
    p.give(RUBY, 3)
    assert p.has(RUBY, 3) and p.take(RUBY, 2) and p.count_item(RUBY) == 1
    FRIENDS[p].append("Ann")
    assert FRIENDS[p] == ["Ann"] and HOME[p] is None
    HOME[p] = p.block_pos
    assert HOME[p] == p.block_pos
    assert PETS[p] == [] and POINTS[p] == {}
    PETS[p].append("cat")
    POINTS[p]["cat"] = 2
    assert PETS[p] == ["cat"] and POINTS[p] == {"cat": 2}
    assert KILLS[p] == 0 and TICKS[p] == 0 and SPEED[p] == 0.0 and FLYING[p] == False and TITLE[p] == ""
    assert BEST[p] is None and NOTE[p] is None
    KILLS[p] += 1
    TICKS[p] += 1
    SPEED[p] += 0.5
    TITLE[p] += "hero"
    assert KILLS[p] == 1 and TICKS[p] == 1 and SPEED[p] == 0.5 and TITLE[p] == "hero"
    assert RUBY in GEMS_items(test)


def GEMS_items(test: Test) -> list[Item]:
    return [i for i in [RUBY, SWORD, Items.DIAMOND] if ItemStack(i).is_(GEMS)]


@mod.test(seconds=10)
async def mobs(test):
    w = test.world
    g = w.spawn(Goblin, test.at(2, 2, 2))
    assert g.health == 30 and g.gold == 3 and g.get_attribute("movement_speed") == 0.3
    pig = w.spawn(RubyPig, test.at(4, 2, 4))
    c = w.spawn("creeper", test.at(5, 2, 5))
    assert isinstance(c, Creeper)
    assert c.get_max_health() == 25.0
    c.ignite()
    assert not c.is_ignited()
    g.health = 10
    g.heal(2)
    assert g.health == 14
    await sleep(0.5)
    assert pig.name == "Old pig" and c.name == "Boo"
    assert g.damage(1000) == False
    pos = g.pos
    g.kill()
    await sleep(0.5)
    drops = [e for e in w.entities_near(pos, 4) if isinstance(e, ItemEntity)]
    assert len(drops) > 0
    assert timer > 0 and raw > 5
    assert any("Goblin:1000" in x for x in hurt_log)


@mod.test
def commands(test):
    s = server()
    a, b = test.at(0, 3, 0), test.at(2, 3, 2)
    s.run(f"fill {a.x} {a.y} {a.z} {b.x} {b.y} {b.z} game:counter")
    p = test_player(test)
    s.run("game")
    assert Config.speed == 1.5 and Config.limits == [1, 2]
    assert server().recipe_manager is not None


@mod.test(seconds=30)
async def real_python(test):
    r = await average([1.0, 2.0, 6.0], "bob")
    assert r["mean"] == 3 and r["n"] == 3
    assert await failing() == "failed"


async def failing() -> str:
    t = broken(1)
    while not t.done():
        await ticks(1)
    return "failed" if t.future.is_completed_exceptionally() else "ok"


class CrateEntity(BlockEntity):
    items: saved[Storage] = Storage(27)


CRATE = mod.block("crate", entity=CrateEntity, sound="wood", tool="axe")
BAG = mod.data("bag", Storage(9))


@CRATE.on_use
def open_crate(player, world, pos):
    crate = world.get_block_entity(pos)
    if isinstance(crate, CrateEntity):
        crate.items.open(player, "Crate")


@mod.test
def storage(test):
    w, p = test.world, test_player(test)
    pos = test.at(3, 2, 3)
    w.set_block(pos, CRATE)
    crate = w.get_block_entity(pos)
    assert isinstance(crate, CrateEntity)
    crate.items.add_item(ItemStack(RUBY, 5))
    tag = crate.save_with_full_metadata(w.registry_access())
    again = BlockEntity.load_static(pos, crate.get_block_state(), tag, w.registry_access())
    assert isinstance(again, CrateEntity) and again.items.get_item(0).count == 5
    w.break_block(pos)
    assert any(isinstance(e, ItemEntity) and e.get_item().id == "game:ruby" for e in w.entities_near(pos, 2))
    BAG[p].add_item(ItemStack(RUBY, 2))
    assert BAG[p].count_item(RUBY) == 2
    ball = p.shoot("snowball", speed=2)
    assert ball.get_owner() == p
    assert w.fill(test.at(4, 3, 4), test.at(5, 4, 5), "stone") == 8


@mixin.wrap_call(LivingEntity, "heal", LivingEntity.setHealth)
def heal_more(self, instance, health, original):
    original(instance, health + 1 if isinstance(self, RubyPig) else health)


@mixin.modify_value(LivingEntity, "heal", LivingEntity.getHealth)
def heal_from(self, value):
    return value + 2 if isinstance(self, RubyPig) else value


@mod.test
def call_mixins(test):
    pig = test.world.spawn(RubyPig, test.at(2, 2, 2))
    pig.health = 5
    pig.heal(1)
    assert pig.health == 9


mod.shaped(HELMET, ["ddd", "d d"], {"d": "dirt"}, id="helm_from_dirt")


# a creature with a model from Blockbench (models/wagger.bbmodel), projectiles, and a block entity that is drawn
@mod.entity(health=40)
class Wagger(Monster):
    def draw(self, pen: Pen):
        pen.move(y=2).glow(0.3)


hit_blocks = 0


@mod.entity(gravity=0.01, item="snowball")
class Pellet(Projectile):
    def on_hit_entity(self, hit):
        hit.entity.damage(6, by=self.owner)

    def on_hit_block(self, hit):
        global hit_blocks
        hit_blocks += 1


class ShelfEntity(BlockEntity):
    item: saved[ItemStack] = ItemStack.EMPTY
    spot: saved[BlockPos | None] = BlockPos(1, 2, 3)

    def draw(self, pen: Pen):
        pen.move(y=1.3).turn(y=pen.age * 3).item(self.item)


SHELF = mod.block("shelf", entity=ShelfEntity)


@mod.test
def a_creature_with_a_model(test):
    w = test.world.spawn(Wagger, test.at(2, 2, 2))
    assert 1.5 < w.health / 20 and w.bb_height > 0.5 and w.bb_width > 0.2
    w.play("wag")
    try:
        w.play("dance")
    except Exception as e:
        assert "wag" in str(e), str(e)
    else:
        raise AssertionError("playing an animation that isn't there should fail")


@mod.test
async def projectiles_hit(test):
    cow = test.world.spawn("cow", test.at(1, 2, 4))
    before = cow.health
    shot = test.world.spawn(Pellet, cow.pos + (0, 0.5, -2))
    shot.set_delta_movement(0, 0, 0.8)
    await sleep(0.5)
    assert cow.health == before - 6, f"{before} -> {cow.health}"
    assert shot.is_removed()
    was = hit_blocks
    test.world.set_block(test.at(4, 2, 4), PILE)
    stopped = test.world.spawn(Pellet, test.at(4, 2, 1))
    stopped.set_delta_movement(0, 0, 0.8)
    await sleep(0.5)
    assert hit_blocks == was + 1 and stopped.is_removed()


@mod.test
def a_drawn_block_entity_tells_the_players(test):
    w = test.world
    p = test.at(3, 2, 1)
    w.set_block(p, SHELF)
    shelf = w.get_block_entity(p)
    assert isinstance(shelf, ShelfEntity)
    shelf.item = ItemStack(Items.DIAMOND)
    shelf.spot = None
    tag = shelf.get_update_tag(w.registry_access())
    assert "diamond" in str(tag), str(tag)
    again = BlockEntity.load_static(p, shelf.get_block_state(), shelf.save_with_full_metadata(w.registry_access()), w.registry_access())
    assert isinstance(again, ShelfEntity)
    assert again.item.item == Items.DIAMOND, str(again.item)
    assert again.spot is None, f"None was saved, but {again.spot} came back"


# enchantments
ENCHANTED: list[str] = []


@mod.enchantment(on="sword", max_level=3, excludes=["sharpness"])
def vampire(attacker: LivingEntity, target: LivingEntity, level: int):
    attacker.heal(level)
    ENCHANTED.append(f"hit {level}")


TOUGH = mod.enchantment(on=["boots", RUBY], protection=2, damage=1.5, attributes={"max_health": 4})
HEX = mod.enchantment(on="anything", curse=True, excludes=[TOUGH, vampire, Enchantments.MENDING])
MARKING = mod.enchantment(on="bow")


@vampire.on_kill
def vampire_kill(attacker, target):
    ENCHANTED.append("kill")


@TOUGH.on_hurt
def tough_hurt(entity, amount, level):
    ENCHANTED.append(f"hurt {level}")


@TOUGH.on_tick
def tough_tick(entity):
    if "tick" not in ENCHANTED:
        ENCHANTED.append("tick")


@HEX.on_mine
def hex_mine(player, pos):
    ENCHANTED.append("mine")


@MARKING.on_hit
def mark(attacker, target):
    target.add_effect("glowing", 5)


@mod.test
async def enchantments(test):
    p = test_player(test)
    sword = vampire.put_on(ItemStack(Items.DIAMOND_SWORD), 2)
    assert vampire.level_of(sword) == 2 and vampire.id == "game:vampire"
    p.set_item_slot(EquipmentSlot.MAINHAND, sword)
    assert vampire.level_of(p) == 2
    cow = test.world.spawn("minecraft:cow", p.pos + (1, 0, 0))
    p.health = 5
    p.attack(cow)
    assert "hit 2" in ENCHANTED and p.health >= 7, f"{ENCHANTED} {p.health}"
    cow.health = 0.1
    await sleep(1.5)
    p.attack(cow)
    assert "kill" in ENCHANTED, str(ENCHANTED)

    other = test.world.spawn("minecraft:cow", p.pos + (2, 0, 0))
    other.set_item_slot(EquipmentSlot.FEET, TOUGH.put_on(ItemStack(Items.IRON_BOOTS), 1))
    await sleep(2)
    assert "tick" in ENCHANTED and other.max_health == 14, f"{ENCHANTED} {other.max_health}"
    other.hurt_server(test.world, test.world.damage_sources().generic(), 4)
    assert "hurt 1" in ENCHANTED, str(ENCHANTED)

    p.set_item_slot(EquipmentSlot.MAINHAND, HEX.put_on(ItemStack(Items.DIAMOND_PICKAXE), 1))
    test.world.set_block(test.at(1, 1, 1), Blocks.STONE)
    p.game_mode.destroy_block(test.at(1, 1, 1))
    assert "mine" in ENCHANTED, str(ENCHANTED)

    target = test.world.spawn("minecraft:cow", p.pos + (0, 0, 3))
    arrow = Arrow(test.world, p, ItemStack(Items.ARROW), MARKING.put_on(ItemStack(Items.BOW), 1))
    arrow.set_pos(target.x, target.y + 0.5, target.z - 1)
    arrow.shoot(0, 0, 1, 1.5, 0)
    test.world.add_fresh_entity(arrow)
    await sleep(1)
    assert target.has_effect("glowing")


@mod.test
def enchantment_rules(test):
    assert vampire.holder().is_(EnchantmentTags.IN_ENCHANTING_TABLE) and HEX.holder().is_(EnchantmentTags.CURSE)
    assert not HEX.holder().is_(EnchantmentTags.IN_ENCHANTING_TABLE)
    assert vampire.holder().value().can_enchant(ItemStack(Items.IRON_SWORD))
    assert not vampire.holder().value().can_enchant(ItemStack(Items.IRON_AXE))
    assert TOUGH.holder().value().can_enchant(ItemStack(RUBY))
    assert TOUGH.book(1).item == Items.ENCHANTED_BOOK


# advancements
COLLECTOR = mod.advancement(title="Collector", description="Get a ruby", get=RUBY)
BOOKWORM = mod.advancement(after=COLLECTOR)
REWARDED: list[str] = []


@mod.advancement(after=COLLECTOR, kill="zombie", xp=7)
def zombie_slayer(player):
    REWARDED.append("zombie")


@mod.advancement(after="story/mine_stone", get=[RUBY, "diamond"], enter="nether", any=True)
def either(player: Player):
    REWARDED.append("either")


SNACK = mod.advancement(after=COLLECTOR, eat="apple")
mod.advancement("everything_else", after=COLLECTOR, eat="bread", place="stone", visit=["desert", "#is_forest"], frame="challenge")
mod.advancement("welcome", always=True)


@mod.test
async def advancements(test):
    p = test_player(test)
    REWARDED.clear()
    assert not COLLECTOR.has(p) and not BOOKWORM.has(p)
    BOOKWORM.give(p)
    assert BOOKWORM.has(p)
    BOOKWORM.take(p)
    assert not BOOKWORM.has(p)
    p.inventory.add(ItemStack(RUBY))
    p.container_menu.broadcast_changes()
    await ticks(2)
    assert COLLECTOR.has(p), "getting the item did not count"
    assert either.has(p) and REWARDED == ["either"], f"{REWARDED}"
    zombie = test.world.spawn("zombie", test.at(1, 2, 3))
    zombie.hurt_server(test.world, test.world.damage_sources().player_attack(p), 100)
    await ticks(2)
    assert zombie_slayer.has(p), "killing did not count"
    assert REWARDED == ["either", "zombie"], f"{REWARDED}"
    zombie_slayer.give(p)
    assert len(REWARDED) == 2, "earned twice"
    ItemStack("apple").finish_using_item(test.world, p)
    assert SNACK.has(p), "eating did not count"


# potions
@mod.effect(kind="beneficial", color=0x33CC66)
def frog_legs(entity: LivingEntity, level: int):
    entity.add_effect("jump_boost", 1.5, level=level + 1)


FROG = mod.potion(frog_legs, reagent=RUBY)
FIREFLY = mod.potion("glowing", reagent="glow_berries", stronger=False, name="the Firefly")
BIG_FROG = mod.potion(frog_legs, base=FROG, reagent="emerald", seconds=30, level=3, longer=False, stronger=False)


@mod.test(seconds=90)
async def potions(test):
    w = test.world
    assert FROG.id == "game:frog" and FROG.longer.id == "game:long_frog" and FROG.stronger.id == "game:strong_frog"
    assert FIREFLY.stronger is None and BIG_FROG.longer is None and BIG_FROG.id == "game:big_frog"
    assert FIREFLY.bottle().hover_name.string == "Potion of the Firefly"
    assert FROG.arrow().hover_name.string == "Arrow of Frog Legs"
    test.set_block((1, 1, 1), "brewing_stand")
    stand = w.get_block_entity(test.at(1, 1, 1))
    assert isinstance(stand, BrewingStandBlockEntity)
    assert stand.can_place_item(3, ItemStack(RUBY)), "the brewing stand does not take the reagent"
    stand.set_item(0, PotionContents.create_item_stack(Items.POTION, Potions.AWKWARD))
    stand.set_item(1, PotionContents.create_item_stack(Items.SPLASH_POTION, Potions.AWKWARD))
    stand.set_item(3, ItemStack(RUBY))
    stand.set_item(4, ItemStack(Items.BLAZE_POWDER))
    await sleep(21)
    assert ItemStack.matches(stand.get_item(0), FROG.bottle()), str(stand.get_item(0))
    assert ItemStack.matches(stand.get_item(1), FROG.splash()), str(stand.get_item(1))
    stand.set_item(3, ItemStack(Items.REDSTONE))
    await sleep(21)
    assert ItemStack.matches(stand.get_item(0), FROG.longer.bottle()), str(stand.get_item(0))
    stand.set_item(3, ItemStack(Items.GUNPOWDER))
    await sleep(21)
    assert ItemStack.matches(stand.get_item(0), FROG.longer.splash()), str(stand.get_item(0))
    cow = w.spawn("cow", test.at(3, 2, 3))
    FROG.bottle().finish_using_item(w, cow)
    assert cow.has_effect(frog_legs)
    await sleep(2)
    assert cow.has_effect("jump_boost")
    cow.discard()
