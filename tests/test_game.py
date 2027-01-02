"""Runs mods inside a real Minecraft server."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from docs_code import DOCS, mods

from pythonite import worldgen
from pythonite import cli
from pythonite.assets import png
from pythonite.project import Project
from pythonite.trades import stacks_to
from pythonite.toolchain import java_env

HERE = Path(__file__).parent


@pytest.mark.parametrize("name", ["game", "lang", "ext", "liquids"])
def test_mod(name, mc, tmp_path, monkeypatch):
    d = tmp_path / name
    shutil.copytree(HERE / "mods" / name, d)
    toml = d / "pythonite.toml"
    toml.write_text(f'minecraft = "{mc}"\n' + toml.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.chdir(d)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["test"]) == 0


def test_stack_sizes(mc, tmp_path, monkeypatch):
    """mod.trade checks its numbers against a list of what stacks how far. It has to agree with the game."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src/main.py").write_text("""from pythonite import *
from net.minecraft.core.registries import BuiltInRegistries
mod = Mod()


@mod.test
def dump(test):
    for item in BuiltInRegistries.ITEM:
        if item != Items.AIR:
            n = ItemStack(item).max_stack_size
            want = int(STACKS.split(f" {item}=")[1].split(" ")[0]) if f" {item}=" in STACKS else 64
            assert n == want, f"{item} stacks to {n}"
""", encoding="utf-8")
    ids = re.findall(r'"([a-z0-9_]+)"', (HERE.parent / "src/pythonite/ids.pyi").read_text(encoding="utf-8").split("ItemId", 1)[1].split("]", 1)[0])
    others = " " + " ".join(f"minecraft:{i}={stacks_to(i)}" for i in ids if stacks_to(i) != 64) + " "
    main = tmp_path / "src/main.py"
    main.write_text(main.read_text(encoding="utf-8").replace("mod = Mod()\n", f"mod = Mod()\nSTACKS = {others!r}\n"), encoding="utf-8")
    (tmp_path / "pythonite.toml").write_text(f'id = "doc"\nname = "Doc"\nminecraft = "{mc}"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["test"]) == 0


def test_dimensions(mc, tmp_path, monkeypatch):
    """The worlds of @mod.test have no added dimensions, so this starts a real server, goes to each one and stops."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src/main.py").write_text(DIMENSIONS, encoding="utf-8")
    (tmp_path / "pythonite.toml").write_text(f'id = "dim"\nname = "Dim"\nminecraft = "{mc}"\n', encoding="utf-8")
    (tmp_path / "textures/sky").mkdir(parents=True)
    (tmp_path / "textures/sky/stars.png").write_bytes(png([[(20, 0, 60, 255)] * 2]))
    (tmp_path / "structures").mkdir()      # as a structure block saves it
    gold = [["###", "###", "###"], ["#.#", "...", "#.#"]]
    (tmp_path / "structures/shrine.nbt").write_bytes(worldgen.structure_file(99999, gold, {"#": ("minecraft:gold_block", {})}, None, False))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    p = Project.load(tmp_path).pick(mc)
    b, tc = cli.do_build(p)
    run = tmp_path / "run"
    props = cli.mods_folder(p, run, b.jar, tc)
    (run / "eula.txt").write_text("eula=true", encoding="utf-8")
    (run / "server.properties").write_text("server-port=0\nonline-mode=false\nmax-tick-time=-1\n", encoding="utf-8")      # all of it is one tick, which takes over a minute on a slow machine
    log = subprocess.run(tc.server_command(*props), cwd=run, env=java_env(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600).stdout
    assert "DIMENSIONS OK 12" in log and "LANDS OK" in log and "PORTAL OK" in log and "PORTAL BROKE OK" in log and "GARDEN OK" in log, log[-6000:]


DIMENSIONS = """\
from pythonite import *
from net.minecraft.world.level.block import Blocks

mod = Mod()
RUBY_BLOCK = mod.block()
GROVE = mod.biome(like="cherry_grove", grass="#d0364a", leaves="#b01030", water=0x902040)
RUBY = mod.dimension(biome="cherry_grove", sky="#ff6a6a")


def land(column: Column):
    top = 64 + int(column.noise(scale=50) * 10 + column.random())
    column.fill(column.bottom, top, "stone")
    if column.noise_at(top, layer=1) > 0:
        column.set(top, Blocks.SAND)


WORLDS = [
    RUBY,
    mod.dimension("evening", biome=["plains", "desert", "snowy_taiga"], time="sunset", clouds="#ffffff"),
    mod.dimension("isles", terrain="islands", biome=["plains", "desert"], mobs=False),
    mod.dimension("sand", terrain="flat", layers=[("bedrock", 1), (RUBY_BLOCK, 2), (Blocks.SAND, 3)], biome="desert"),
    mod.dimension("empty", terrain="void", sky="#000000", light=1, clouds=False),
    mod.dimension("deep", terrain="caves"),
    mod.dimension("hot", terrain="nether", scale=1),
    mod.dimension("far", terrain="end"),
    mod.dimension("huge", terrain="amplified"),
    mod.dimension("own", terrain=land, biome=["plains", "desert"], sky="stars"),
    mod.dimension("grove", biome=[GROVE, "desert"]),
    mod.dimension("tinted", biome=GROVE, sky="#ff0000"),
]
PEAKS = mod.biome(like="snowy_slopes", terrain="mountains", layers=[("snow_block", 2), "stone"])
SANDS = mod.biome(like="desert", terrain="dunes", layers=[("red_sand", 3), "terracotta"], ores=[(RUBY_BLOCK, 20, (0, 60))])


def middle(place: Place):
    place.height = 80 if place.x < 0 else 40
    if place.x < -200:
        place.biome = SANDS


LAID = mod.dimension("laid", layout=middle, biome=[PEAKS, SANDS], sea=63)
ISLES = mod.dimension("archipelago", layout="archipelago", biome=[PEAKS, SANDS], island_size=120, blend=0)
FLOWER = mod.plant()
FLOWERS = mod.scatter(FLOWER, every=1, size=40)
HUT = mod.structure("hut", layers=[["###", "###", "###"]], key={"#": RUBY_BLOCK}, spacing=2)
SHRINE = mod.structure(spacing=2)
MEADOW = mod.biome(terrain="flat", vegetation=False, decorations=[FLOWERS, "patch_pumpkin"], structures=[HUT, SHRINE])
GARDEN = mod.dimension("garden", biome=MEADOW)
mod.ore(RUBY_BLOCK)
mod.portal(RUBY, frame=RUBY_BLOCK)
mod.portal("nether", frame=Blocks.GOLD_BLOCK, id="gate", flat=True, shape=["###", "#.#", "###"], light="stick")


@mod.on.server_start
def visit(server: Server):
    seen = 0
    for world in WORLDS:
        level = server.get_level(world)
        assert level is not None
        stand = server.overworld().spawn("armor_stand", BlockPos(0, 100, 0))
        stand.go_to(world)
        seen += 1
    # the function of "own" made the land there
    own = server.get_level(WORLDS[9])
    assert own.get_block(BlockPos(8, -64, 8)) != "air" and own.get_block(BlockPos(8, 100, 8)) == "air"
    # a layout says where land and sea are, and the biomes build on it
    laid = server.get_level(LAID)
    assert laid.get_block(BlockPos(-300, 60, 0)) != "air" and laid.get_block(BlockPos(300, 62, 0)) == "water"
    assert laid.get_block(BlockPos(300, 80, 0)) == "air"
    top = 120
    while laid.get_block(BlockPos(-300, top, 0)) == "air":
        top -= 1
    assert laid.get_block(BlockPos(-300, top, 0)) in (Blocks.RED_SAND, Blocks.DEAD_BUSH, Blocks.CACTUS, Blocks.SHORT_DRY_GRASS, Blocks.TALL_DRY_GRASS, Blocks.CACTUS_FLOWER)
    server.get_level(ISLES).get_block(BlockPos(0, 0, 0))
    print("LANDS OK")
    # what a biome lists stands on its ground
    garden = server.get_level(GARDEN)
    found: set[str] = set()
    for x in range(0, 96):
        for z in range(0, 96):
            for y in range(55, 90):
                block = garden.get_block(BlockPos(x, y, z))
                if block == RUBY_BLOCK:
                    found.add("hut")
                elif block == Blocks.GOLD_BLOCK:
                    found.add("shrine")
                elif block == FLOWER:
                    found.add("flower")
    print(f"GARDEN found {found}")
    if len(found) == 3:
        print("GARDEN OK")
    print(f"DIMENSIONS OK {seen}")
    # a frame with its portal, and an item lying in it
    server.run("forceload add 320 320")
    server.run("execute in dim:ruby run forceload add 320 320")
    server.run("fill 320 100 320 323 104 320 dim:ruby_block")
    server.run("fill 321 101 320 322 103 320 dim:ruby_portal[axis=x]")
    server.run("summon item 321.5 101 320.5 {Item:{id:\\"minecraft:stick\\"},Tags:[\\"traveller\\"]}")
    after(1, lambda: arrived(server, 30))


def arrived(server: Server, looks: int):
    # a busy machine can take a while to load the other side, so look once a second
    server.run("execute in dim:ruby if entity @e[type=item,tag=traveller] run say PORTAL OK")
    if looks > 1:
        after(1, lambda: arrived(server, looks - 1))
        return
    # the frame breaks, and the portal goes with it
    server.run("setblock 320 102 320 air")
    if server.overworld().get_block(BlockPos(321, 102, 320)) == "air":
        print("PORTAL BROKE OK")
    server.halt(False)
"""


@pytest.mark.parametrize("extra", sorted((HERE / "guide").glob("*.py")), ids=lambda p: p.stem)
def test_guide_does_what_it_says(extra, mc, tmp_path, monkeypatch):
    """The examples of a page, with a test added that uses them."""
    page = next(DOCS.rglob(extra.stem + ".md"))
    (tmp_path / "src").mkdir()
    (tmp_path / "src/main.py").write_text(mods(page)[0] + "\n\n" + extra.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "pythonite.toml").write_text(f'id = "doc"\nname = "Doc"\nminecraft = "{mc}"\n' + ('requirements = ["numpy>=2"]\n' if "packages" in extra.stem else ""), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["test"]) == 0
