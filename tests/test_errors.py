"""Mistakes that beginners make must give a clear message on the right line."""
import pytest

from pythonite.errors import CompileErrors

HEAD = "from pythonite import *\nmod = Mod()\n"
CASES = {
    "potion without a reagent": ("L = mod.potion('luck')", 3, "needs `reagent`", ""),
    "potion of no effect": ("L = mod.potion('lucky', reagent='emerald')", 3, 'no effect called "lucky"', "luck"),
    "potion reagent taken": ("L = mod.potion('luck', reagent='rabbit_foot')", 3, "already brews something else", "another reagent"),
    "two potions, one recipe": ("A = mod.potion('luck', reagent='emerald')\nB = mod.potion('glowing', reagent='emerald')", 4, "two potions are brewed", ""),
    "potion from no potion": ("L = mod.potion('luck', reagent='emerald', base='awkard')", 3, 'no potion "awkard"', "awkward"),
    "misspelled method": ("@mod.item()\ndef a(player):\n    player.tel('x')", 5, "Player has no `tel`", "did you mean `tell`"),
    "misspelled name": ("RUBY = mod.item()\nmod.shapeless(RUBI, ['stick'])", 4, "`RUBI` is not defined", "RUBY"),
    "missing import": ("@mod.item()\ndef a(player):\n    x = AABB(player.block_pos)", 5, "`AABB` is not defined", "from net.minecraft.world.phys import AABB"),
    "wrong game id": ("@mod.item()\ndef a(player):\n    player.give('dimond')", 5, 'no item called "dimond"', "diamond"),
    "wrong option": ("RUBY = mod.item(max_cout=1)", 3, "no option `max_cout`", "max_count"),
    "bad id": ("RUBY = mod.item('My Ruby')", 3, "can't be used as an id", "my_ruby"),
    "same id twice": ("A = mod.item('x')\nB = mod.item('x')", 4, 'two items called "x"', ""),
    "not every entity has health": ("@mod.item()\ndef a(player):\n    t = player.looking_at_entity()\n    t.health = 3", 6, "Entity has no `health`", ""),
    "unknown parameter": ("@mod.item()\ndef a(player, wrld):\n    pass", 4, "`wrld` is not available here", "world"),
    "missing type": ("def f(x):\n    return x\nprint(f(1))", 3, "parameter `x` needs a type hint", "x: int"),
    "storage data without a size": ("BAG = mod.data('bag', type=Storage)", 3, "how many slots", "Storage(27)"),
    "storage field without a size": ("class E(BlockEntity):\n    items: saved[Storage]", 4, "how many slots", "Storage(27)"),
    "empty list": ("NAMES = []", 3, "`NAMES` needs a type hint", "list[str]"),
    "text plus number": ("@mod.item()\ndef a(player):\n    player.tell('n: ' + 3)", 5, "can't add str and int", "f-string"),
    "wrong argument": ("@mod.item()\ndef a(player):\n    player.launch('up')", 5, "", ""),
    "client code on the server": ("@mod.item()\ndef a(player):\n    close_screen()", 5, "close_screen", "client_call"),
    "python package outside": ("import numpy", 3, "`numpy` can't be imported here", "@python"),
    "unknown event": ("@mod.on.player_joined\ndef a(player):\n    pass", 3, "no event `player_joined`", "player_join"),
    "decorator as call": ("X = mod.key('G')", 3, "used as a decorator", "@mod.key"),
    "item inside a function": ("@mod.item()\ndef a(player):\n    mod.item('b')", 5, "must be at the top level", ""),
    "yield": ("def f() -> int:\n    yield 1", 4, "yield", "list"),
    "bad mixin method": ("from net.minecraft.world.entity.monster import Creeper\n@mixin(Creeper, 'tock')\ndef a(self):\n    pass", 4, "no method `tock`", "tick"),
    "missing player in call": ("@mod.server_call\ndef a(n: int):\n    pass", 4, "must be `player`", ""),
    "await in try": ("@mod.item()\nasync def a(player):\n    try:\n        await sleep(1)\n    except Exception:\n        pass", 5, "`await`", "own async function"),
    "drawing a creature": ("from net.minecraft.world.entity.monster import Monster\n@mod.entity()\nclass G(Monster):\n    def draw(self, pen):\n        pen.glow(1)", 6, "needs a model from Blockbench", "models/g.bbmodel"),
    "projectile without a look": ("@mod.entity()\nclass B(Projectile):\n    pass", 4, "how should B look", "item="),
    "missing model": ("@mod.entity(model='nothing')\nclass G(Entity):\n    pass", 3, "there is no models/nothing.bbmodel", "Save Project"),
    "health for a thing": ("@mod.entity(health=3)\nclass G(Entity):\n    pass", 3, "`health` is for creatures", ""),
    "missing abstract method": ("from net.minecraft.world.entity.ai.goal import Goal\nclass G(Goal):\n    pass", 4, "still needs", "can_use"),
    "unknown villager": ("mod.trade('farmr', wants='emerald', gives='stick')", 3, "no villager", "farmer"),
    "trade level": ("mod.trade('farmer', wants='emerald', gives='stick', level=6)", 3, "from 1 (novice) to 5", ""),
    "too many swords": ("mod.trade('farmer', wants='emerald', gives=('iron_sword', 2))", 3, "only 1 of iron_sword", "one at a time"),
    "price over a stack": ("mod.trade('farmer', wants=('ender_pearl', 20), gives='stick')", 3, "only 16 of ender_pearl", ""),
    "two of your own tool": ("S = mod.sword()\nmod.trade('farmer', wants='emerald', gives=(S, 2))", 4, "only 1 of s", ""),
    "three prices": ("mod.trade('farmer', wants=['emerald', 'stick', 'dirt'], gives='stone')", 3, "two slots", ""),
    "trader level": ("mod.trade('wandering_trader', wants='emerald', gives='stick', level=2)", 3, "no levels", "rare"),
    "unknown terrain": ("W = mod.dimension(terrain='flatt')", 3, "no terrain", "flat"),
    "unknown biome": ("W = mod.dimension(biome='plans')", 3, 'no biome "plans"', "plains"),
    "layers without flat": ("W = mod.dimension(layers=[('sand', 1)])", 3, "only for terrain", ""),
    "sun in the nether": ("W = mod.dimension(terrain='nether', time='noon')", 3, "no sun", ""),
    "color by name": ("W = mod.dimension(fog='red')", 3, "is a color", "#ff8800"),
    "missing sky picture": ("W = mod.dimension(sky='stars')", 3, "there is no textures/sky/stars.png", "#ff8800"),
    "unknown like": ("B = mod.biome(like='plans')", 3, 'no biome "plans"', "plains"),
    "not a biome": ("X = mod.item('x')\nW = mod.dimension(biome=X)", 4, "takes a biome", "mod.biome"),
    "liquid like what": ("mod.liquid('acid', like='milk')", 3, "like \"water\" or like \"lava\"", ""),
    "liquid spreads too far": ("mod.liquid('acid', spread=9)", 3, "from 1 to 7", ""),
    "portal hole in shape": ("W = mod.dimension()\nmod.portal(W, frame='stone', shape=['#.', '##'])", 4, "all four sides", ""),
    "portal unknown letter": ("W = mod.dimension()\nmod.portal(W, frame='stone', shape=['###', '#.#', '#G#'])", 4, 'which block is "G"', "key"),
    "portal to nowhere": ("mod.portal('ruby', frame='stone')", 3, "there is no dimension", "nether"),
    "structure without a file": ("H = mod.structure('hut')", 3, "what does", "structure block"),
    "unknown decoration": ("B = mod.biome(decorations=['patch_pumpkn'])", 3, "no decoration", "patch_pumpkin"),
    "decoration of the wrong kind": ("A = mod.item('a')\nB = mod.biome(decorations=[A])", 4, "mod.scatter", ""),
    "structures takes structures": ("B = mod.biome(structures=['village'])", 3, "mod.structure", ""),
    "unknown place": ("mod.scatter('poppy', where='plans')", 3, 'no place "plans"', "plains"),
    "layer letter": ("mod.structure('h', layers=[['#']])", 3, 'which block is "#"', "key"),
    "unknown land": ("B = mod.biome(terrain='hill')", 3, 'no terrain "hill"', "hills"),
    "unthick layer": ("B = mod.biome(layers=['sand', 'stone'])", 3, "only the last layer", ""),
    "land in a nether": ("B = mod.biome(terrain='hills')\nW = mod.dimension(terrain='nether', biome=B)", 4, "shape their own land", "function"),
    "unknown layout": ("W = mod.dimension(layout='isles')", 3, 'no layout "isles"', ""),
    "island size alone": ("W = mod.dimension(island_size=100)", 3, "goes with a ready-made layout", "archipelago"),
    "grass belongs to biomes": ("W = mod.dimension(grass='#ff0000')", 3, "no option `grass`", ""),
    "unknown goal": ("from net.minecraft.world.entity.monster import Monster\n@mod.entity(goals=['wandr'])\nclass G(Monster):\n    pass", 4, 'no goal "wandr"', "wander"),
    "melee without damage": ("from net.minecraft.world.entity.animal.pig import Pig\n@mod.entity(goals=['melee'])\nclass G(Pig):\n    pass", 4, "how hard it hits", "damage="),
    "goal for nothing": ("@mod.goal\ndef a():\n    pass", 4, "takes the creature first", "def a(mob)"),
    "goal that needs a value in goals=": ("from net.minecraft.world.entity.monster import Monster\n@mod.goal\ndef a(mob, word: str):\n    pass\n@mod.entity(goals=[a])\nclass G(Monster):\n    pass", 7, "needs `word`", "add_goal"),
    "goal with a wrong value": ("from net.minecraft.world.entity.monster import Monster\n@mod.goal\ndef a(mob, n: int):\n    pass\n@mod.entity()\nclass G(Monster):\n    def register_goals(self):\n        self.goal_selector.add_goal(1, a(self, 'x'))", 10, "`n`", ""),
    "goal for a player": ("@mod.goal\ndef a(mob: Player):\n    pass", 4, "only creatures have goals", "def a(mob)"),
    "goal for another creature": ("from net.minecraft.world.entity.animal.pig import Pig\nfrom net.minecraft.world.entity.monster import Monster\n@mod.goal\ndef a(mob: Pig):\n    pass\n@mod.entity(goals=[a])\nclass G(Monster):\n    pass", 8, "is for Pig", "extends Pig"),
    "not a goal": ("from net.minecraft.world.entity.monster import Monster\nRUBY = mod.item()\n@mod.entity(goals=[RUBY])\nclass G(Monster):\n    pass", 5, "your own @mod.goal", "wander"),
    "goal for unknown mobs": ("@mod.goal(mobs=['zombi'])\ndef a(mob):\n    pass", 3, "no creature", "zombie"),
    "goal on a thing": ("@mod.entity()\nclass G(Entity):\n    def draw(self, pen):\n        pass\n    @mod.goal\n    def a(self):\n        pass", 7, "only creatures have goals", "tick"),
    "goal with arguments": ("from net.minecraft.world.entity.monster import Monster\n@mod.entity()\nclass G(Monster):\n    @mod.goal\n    def a(self, player):\n        pass", 7, "only `self`", "self.target"),
    "wrong goal option": ("from net.minecraft.world.entity.monster import Monster\n@mod.entity()\nclass G(Monster):\n    @mod.goal(every=2)\n    def a(self):\n        pass", 6, "no option `every`", "cooldown"),
    "screen background without gui": ("class S(Screen):\n    def draw_background(self):\n        pass", 4, "draw_background needs exactly self and gui", "def draw_background(self, gui)"),
    "advancement after nothing": ("mod.advancement('a', after='story/mine_stnoe')", 3, "no advancement", "mine_stone"),
    "advancement unknown creature": ("mod.advancement('a', kill='zombi')", 3, "no creature", "zombie"),
    "advancement kill a class": ("from net.minecraft.world.entity.monster import Monster\nmod.advancement('a', kill=Monster)", 4, "takes a creature", "mod.entity"),
    "advancement place an item": ("mod.advancement('a', place='diamond')", 3, "takes a block", "get="),
    "advancement enter nowhere": ("mod.advancement('a', enter='ruby')", 3, "there is no dimension", "nether"),
    "advancement unknown biome": ("mod.advancement('a', visit='desrt')", 3, 'no biome "desrt"', "desert"),
    "advancement always and get": ("mod.advancement('a', get='stick', always=True)", 3, "everyone has it", "take out always"),
    "advancement frame": ("mod.advancement('a', frame='gold')", 3, "no frame", "challenge"),
    "advancement background": ("mod.advancement('a', background='sky')", 3, "no background", "stone"),
    "advancement background and after": ("mod.advancement('a', after='story/root', background='end')", 3, "starts a tab", "take out"),
    "advancement two alike": ("mod.advancement('a')\nmod.advancement('a')", 4, "two advancements", ""),
    "advancement in a recipe": ("A = mod.advancement()\nmod.shapeless('stick', [A])", 4, "not an advancement", ""),
    "python syntax": ("def f(:\n    pass", 3, "", ""),
    "particle with options": ("@mod.item()\ndef a(player, world):\n    world.particles('dragon_breath', player)", 5, "needs extra options", "PowerParticleOption"),
    "misspelled particle": ("@mod.item()\ndef a(player, world):\n    world.particles('flamee', player)", 5, 'no particle called "flamee"', "flame"),
    "color without a spawn egg": ("from net.minecraft.world.entity.monster import Monster\n@mod.entity(spawn_egg=False, color=0xA2362A)\nclass G(Monster):\n    pass", 4, "spawn_egg=False", "remove color="),
    "attribute set again after isinstance": ("from net.minecraft.world.entity import LivingEntity\nclass H:\n    who: Entity | None = None\n@mod.item()\ndef a(player):\n    h = H()\n    if isinstance(h.who, LivingEntity):\n        h.who = player.looking_at_entity()\n        h.who.add_effect('speed', 5)", 11, "Entity has no `add_effect`", ""),
}


@pytest.mark.parametrize("case", CASES)
def test_message(case, make):
    code, line, message, hint = CASES[case]
    with pytest.raises(CompileErrors) as e:
        make({"src/main.py": HEAD + code})
    err = e.value.errors[0]
    text = e.value.render()
    print(text)
    assert message in err.message
    assert hint in f"{err.hint} {err.message}"
    assert err.line == line
    assert "Traceback" not in text and "Java did not accept" not in text


def test_types_that_python_users_expect(make):
    """int() of a boxed number, isinstance() of a class from a later file, and narrowing of attributes."""
    mobs = "from pythonite import *\nfrom net.minecraft.world.entity.monster import Monster\nmod = Mod()\n@mod.entity()\nclass Clone(Monster):\n    pass\n"
    main = HEAD + """from mobs import Clone
from net.minecraft.world.entity import LivingEntity
from net.minecraft.world.phys import EntityHitResult
CHAKRA = mod.data('chakra', type=float)
COUNT = mod.data('count', type=int)
COST: dict[str, float] = {'a': 1.5}

@mod.item()
def jonin(player, world):
    n: int = int(CHAKRA[player]) + int(COST['a'])
    x: float = float(COUNT[player]) + float(COST['a'])
    for e in world.entities_near(player, 5):
        if isinstance(e, Clone):
            e.set_health(n + x)

@mod.entity(item='snowball')
class Ball(Projectile):
    def on_hit_entity(self, hit: EntityHitResult):
        if not isinstance(hit.entity, LivingEntity):
            return
        hit.entity.add_effect('speed', 5)
"""
    b = make({"src/main.py": main, "src/mobs.py": mobs})
    assert b.compiler.assets.zombies == {"textures/entity/clone.png": "Clone"}
    assert "textures/item/jonin.png" in b.compiler.assets.stand_ins
