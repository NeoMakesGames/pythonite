from pythonite import *

mod = Mod()

RUBY = mod.item(name="Ruby")
RUBY_BLOCK = mod.block("ruby_block", tool="pickaxe", sound="metal")

mod.shaped(RUBY_BLOCK, ["rrr", "rrr", "rrr"], {"r": RUBY})


@mod.item(max_count=1, cooldown=0.5)
def lightning_wand(player):
    """Right-click to strike whatever you are looking at."""
    target = player.looking_at(50)
    if target:
        player.world.strike_lightning(target)


@mod.on.player_join
def welcome(player):
    player.tell(f"Welcome, {player.name}!")


@mod.command
def ruby(player, count: int = 1):
    """/ruby 5"""
    player.give(RUBY, count)
    return f"Here you go: {count}"


@mod.test
def rubies_can_be_given(test):
    player = test_player(test)
    player.give(RUBY, 3)
    assert player.count_item(RUBY) == 3
