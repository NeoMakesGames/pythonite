from pythonite import *
from main import mod, MANA, cast

shown_mana = 0


@mod.client_call
def show_mana(player, amount: int):
    global shown_mana
    shown_mana = amount
    player.tell(f"Mana {amount}")


@mod.key("G", name="Cast spell")
def cast_key(player):
    if player.sneaking:
        open_screen(SpellScreen())
    else:
        cast("fire", 3, [1, 2])


@mod.hud
def mana_bar(gui, player):
    gui.bar(10, gui.height - 30, 80, 6, MANA[player] / 100, 0x3366FF)
    gui.text(f"{shown_mana}", 10, 10)
    gui.image(mod.id("textures/item/ruby.png"), 5, 5, 16, 16)
    gui.item(player.held_item, 30, 30)


class SpellScreen(Screen):
    def __init__(self):
        super().__init__("Spells")
        self.clicks = 0

    def init(self):
        self.button("Fire", self.width // 2 - 50, 60, 100, 20, self.fire)
        self.box = self.text_box(20, 20, 100, 18)

    def fire(self):
        self.clicks += 1
        cast("fire", self.clicks, [])
        self.on_close()

    def extract_render_state(self, graphics, mouse_x, mouse_y, a):
        super().extract_render_state(graphics, mouse_x, mouse_y, a)
        graphics.centered(self.title, self.width // 2, 20)

    def is_pause_screen(self):
        return False
