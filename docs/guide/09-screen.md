# 9. The player's screen

Minecraft is two programs. The **server** has the real world, with its blocks, creatures and inventories. The **client** is on each player's computer; it draws the picture and reads the keyboard. Alone in your own world you run both, but they are still separate.

Everything so far ran on the server. The things in this chapter run on the client.

| Runs on the server | Runs on the client |
|---|---|
| items, blocks, events, commands, `mod.every` | `@mod.hud`, `@mod.key`, screens, `@mod.client_call` |

If you mix them up, Pythonite tells you when you build. It can't happen that your mod works for you and crashes on a server because of this.

## Drawing on the screen

```python
from pythonite import *

mod = Mod()

MANA = mod.data("mana", 100, synced=True)


@mod.hud
def mana_bar(gui: Gui, player: Player):
    gui.bar(10, gui.height - 20, 80, 6, MANA[player] / 100, 0x3366FF)
    gui.text(f"{MANA[player]} mana", 10, gui.height - 32)
```

This runs on every frame. `synced=True` is needed because `MANA` belongs to the server, and this way the player's computer gets a copy. You can draw with `gui.text`, `centered`, `rect`, `bar`, `image` and `item`. Colours are written `0xRRGGBB`, like in web pages.

![A blue mana bar above the hotbar](../images/hud.png)

## Keys

```python
@mod.key("G", name="Cast spell")
def cast_key(player: Player):
    cast("fire", 2)
```

The player can change the key in the game's controls. `hold=True` runs it on every tick while the key is down.

## Asking the server

A key is pressed on the client, but only the server may shoot a fireball. `@mod.server_call` connects them. You call it on the client and it runs on the server:

```python
@mod.server_call
def cast(player: Player, spell: str, power: int):
    if spell != "fire" or MANA[player] < 10:
        return
    power = clamp(power, 1, 3)
    MANA[player] -= 10
    player.shoot("fireball", speed=power)
```

`player` is filled in for you: it is whoever pressed the key. The other parameters need types, because they travel over the network.

A modified client can send anything it wants, so check the values on the server. Here nobody gets a free spell by sending `power=1000`.

The other direction is `@mod.client_call`. You call it on the server with a player, and it runs on that player's computer:

```python
shake = 0


@mod.client_call
def start_shaking(player: Player, strength: int):
    global shake
    shake = strength


@mod.on.player_death
def died(player: Player):
    start_shaking(player, 10)
```

## Screens

A screen with buttons is a class:

```python
class SpellBook(Screen):
    def __init__(self):
        super().__init__("Spell Book")

    def init(self):
        middle = self.width // 2
        self.button("Small fire", middle - 60, 60, 120, 20, lambda: self.choose(1))
        self.button("Big fire", middle - 60, 85, 120, 20, lambda: self.choose(3))
        self.word = self.text_box(middle - 60, 115, 120, 18)

    def choose(self, power: int):
        cast("fire", power)
        self.on_close()

    def extract_render_state(self, gui: Gui, mouse_x: int, mouse_y: int, a: float):
        super().extract_render_state(gui, mouse_x, mouse_y, a)
        gui.centered(self.title, self.width // 2, 30)


@mod.key("B", name="Open spell book")
def open_book(player: Player):
    open_screen(SpellBook())
```

`extract_render_state` is the game's name for "draw this screen". `self.word.value` is what the player typed.

![A screen with two buttons and a text box](../images/screen.png)

To open a screen from an item, which runs on the server, go through a client call:

```python
@mod.client_call
def show_book(player: Player):
    open_screen(SpellBook())


@mod.item(max_count=1)
def spell_book(player: Player):
    show_book(player)
```

Next: [Minecraft's own classes](10-minecraft-classes.md)
