# 9. The player's screen

Minecraft is two programs. The **server** has the real world, with its blocks, creatures and inventories. The **client** is on each player's computer; it draws the picture and reads the keyboard. Alone in your own world you run both, but they are still separate.

Everything so far ran on the server. The things in this chapter run on the client, and [containers](#containers) on both.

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

This runs on every frame. `synced=True` is needed because `MANA` belongs to the server, and this way the player's computer gets a copy. You can draw with `gui.text`, `centered`, `rect`, `bar`, `image`, `item`, `panel` and `slot`. Colours are written `0xRRGGBB`, like in web pages.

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

    def draw(self, gui: Gui):
        gui.centered(self.title, self.width // 2, 30)


@mod.key("B", name="Open spell book")
def open_book(player: Player):
    open_screen(SpellBook())
```

`draw` runs for every frame, after the buttons are drawn, so what it draws goes on top of them. The mouse is at `gui.mouse_x` and `gui.mouse_y`. `self.word.value` is what the player typed.

![A screen with two buttons and a text box](../images/screen.png)

### A panel like Minecraft's

Something that belongs behind the buttons, such as a background, goes into `draw_background`:

```python
class Backpack(Screen):
    def __init__(self):
        super().__init__("Backpack")

    def init(self):
        self.button("Close", self.width // 2 - 60, 74, 120, 20, self.on_close)

    def draw_background(self, gui: Gui):
        left = self.width // 2 - 88
        gui.panel(left, 50, 176, 80)
        gui.centered(self.title, self.width // 2, 58, 0x404040, shadow=False)
        gui.slot(left + 80, 104, ItemStack(Items.DIAMOND, 3))
        if gui.hovered(left + 80, 104, 16, 16):
            gui.tooltip("Diamonds\n&7Three of them")


@mod.key("N", name="Open backpack")
def open_backpack(player: Player):
    open_screen(Backpack())
```

![A grey panel with a title, a button and a slot with three diamonds, and a tooltip next to the mouse](../images/panel.png)

- `gui.panel` is the grey box that Minecraft's own windows have.
- `gui.slot(x, y)` is an inventory slot. Give it an `ItemStack` to show an item in it. Like in a container, `x` and `y` are where the item goes. It is only a picture: for slots that players can put things into, use a [container](#containers).
- `gui.tooltip` shows a text next to the mouse, on top of everything. `gui.hovered` says whether the mouse is over a rectangle.
- Dark text on a light panel looks best without its shadow: `shadow=False`.

To open a screen from an item, which runs on the server, go through a client call:

```python
@mod.client_call
def show_book(player: Player):
    open_screen(SpellBook())


@mod.item(max_count=1)
def spell_book(player: Player):
    show_book(player)
```

## Containers

A machine with slots needs both sides: the server holds the items, and the player's computer draws the window. `@mod.container` lets you write it once:

```python
class CrusherEntity(BlockEntity):
    items: saved[Storage] = Storage(2)
    progress: saved[int] = 0
    running: saved[bool] = False

    def tick(self):
        stack = self.items.get_item(0)
        if not self.running or stack.is_empty():
            return
        self.progress += 1
        if self.progress >= 40:
            self.progress = 0
            stack.shrink(1)
            out = self.items.get_item(1)
            if out.is_empty():
                self.items.set_item(1, ItemStack(Items.GRAVEL))
            else:
                out.grow(1)
            self.items.set_changed()


@mod.container(title="Crusher")
def crusher_menu(menu, box: CrusherEntity):
    menu.slot(box.items, 0, 44, 30, only=Items.COBBLESTONE)
    menu.slot(box.items, 1, 116, 30, output=True)
    menu.bar(box.progress / 40, 68, 35, width=42)
    menu.text(f"Done: {box.progress}/40", 8, 54)
    if menu.button("Stop" if box.running else "Start", 118, 52):
        box.running = not box.running


CRUSHER = mod.block(entity=CrusherEntity, tool="pickaxe", sound="metal")


@CRUSHER.on_use
def open_crusher(player, pos):
    crusher_menu.open(player, pos)
```

![The Crusher window: two slots, a bar, a text and a Start button above the player's inventory](../images/container.png)

- `menu.slot` shows one place of a `Storage`, and `menu.slots` a whole grid. `only=` accepts one kind of item, and `output=True` lets players only take.
- `menu.text` and `menu.bar` show what is so right now: the function runs again for every picture.
- `menu.button` is `True` when the player has just pressed it. That happens on the server, so change things only inside this `if`.
- Shift-click moves items into the slots that take them and back, by itself.

The function places the slots once, when the window opens, so always make the same slots. A container doesn't need a block: `def bag(menu)` can show `BAG[menu.player]`, where `BAG = mod.data("bag", Storage(5))`, and you open it with `bag.open(player)`.

In a [test](13-testing.md), `test.press(player, "Start")` presses a button and `test.shift_click(player, slot)` shift-clicks.

Next: [Minecraft's own classes](10-minecraft-classes.md)
