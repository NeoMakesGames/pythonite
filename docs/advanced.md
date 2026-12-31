# Advanced examples

Three complete pieces for which Pythonite has no shortcut, made only with Minecraft's and Fabric's own classes. They show how far you can go in Python, and are a good start for your own.

You should know [Minecraft's own classes](guide/10-minecraft-classes.md) first. Each example goes into a mod that starts with `from pythonite import *` and `mod = Mod()`.

## A container with its own screen

For most windows, [`@mod.container`](guide/09-screen.md#containers) is all you need. This is the long way, with the game's own classes, for when you want full control. A trash can: what you put in it is gone when you close it. A container has two parts. The *menu* exists on both sides and knows the slots, and the *screen* draws it on the client.

![The trash can's screen](images/trash.png)

```python
from net.minecraft.core import Registry
from net.minecraft.core.registries import BuiltInRegistries
from net.minecraft.world import SimpleContainer, SimpleMenuProvider
from net.minecraft.world.entity.player import Inventory
from net.minecraft.world.flag import FeatureFlags
from net.minecraft.world.inventory import AbstractContainerMenu, MenuType, Slot
from net.minecraft.client.gui.screens.inventory import AbstractContainerScreen


class TrashMenu(AbstractContainerMenu):
    def __init__(self, id: int, inventory: Inventory):
        super().__init__(TRASH_MENU, id)
        self.trash = SimpleContainer(3)
        for i in range(3):
            if MINECRAFT >= "26.4":
                self.add_slot(Slot(self.trash, i, 62 + i * 18, 20, Slot.Section.CONTAINER))
            else:
                self.add_slot(Slot(self.trash, i, 62 + i * 18, 20))
        self.add_standard_inventory_slots(inventory, 8, 51)

    def quick_move_stack(self, player: Player, slot_index: int):
        slot = self.slots[slot_index]
        if slot_index >= 3 and slot.has_item():
            slot.set_by_player(ItemStack.EMPTY)
        return ItemStack.EMPTY

    def still_valid(self, player: Player):
        return True


TRASH_MENU: MenuType[TrashMenu] = Registry.register(BuiltInRegistries.MENU, mod.id("trash"), MenuType(TrashMenu, FeatureFlags.VANILLA_SET))


class TrashScreen(AbstractContainerScreen[TrashMenu]):
    def __init__(self, menu: TrashMenu, inventory: Inventory, title: Text):
        super().__init__(menu, inventory, title, 176, 133)

    def paint(self, gui: Gui):
        gui.rect(self.left_pos, self.top_pos, self.image_width, self.image_height, 0xC6C6C6)
        for slot in self.menu.slots:
            gui.rect(self.left_pos + slot.x - 1, self.top_pos + slot.y - 1, 18, 18, 0x8B8B8B)

    if MINECRAFT >= "26.4":
        def extract_contents(self, gui: Gui):
            self.paint(gui)
            super().extract_contents(gui)
    else:
        def extract_contents(self, gui: Gui, mouse_x: int, mouse_y: int, a: float):
            self.paint(gui)
            super().extract_contents(gui, mouse_x, mouse_y, a)


menu_screen(TRASH_MENU, TrashScreen)


@mod.block()
def trash_can(player: Player):
    player.open_menu(SimpleMenuProvider(lambda id, inventory, p: TrashMenu(id, inventory), "Trash"))
```

- `MenuType(TrashMenu, ...)` and `menu_screen(TRASH_MENU, TrashScreen)` want a function that makes the object. Give them the class. In Java this is `TrashMenu::new`.
- `Registry.register(...)` is how the game registers everything. `mod.item` and the others do this for you.
- Screens only exist on the client, so Pythonite moves the `menu_screen` line to the client part of your mod.
- Minecraft 26.4 changed how slots and container screens are written. The `if MINECRAFT` parts let the same file work before and after that; leave them out if you make your mod for one version. See [several versions](guide/14-sharing.md#several-minecraft-versions).

## A block that draws something

A pedestal that shows the item you put on it, turning slowly. The block entity sends its item to the players, and a *block entity renderer* draws it.

![A sword floating above a pedestal](images/pedestal.png)

```python
from net.minecraft.client.renderer.blockentity import BlockEntityRenderer, BlockEntityRendererProvider
from net.minecraft.client.renderer.blockentity.state import BlockEntityRenderState
from net.minecraft.client.renderer.item import ItemStackRenderState
from net.minecraft.world.item import ItemDisplayContext
from net.minecraft.network.protocol.game import ClientboundBlockEntityDataPacket
from com.mojang.math import Axis
from net.minecraft.client.renderer.texture import OverlayTexture


class PedestalEntity(BlockEntity):
    item: saved[ItemStack] = ItemStack.EMPTY

    def get_update_tag(self, registries):
        return self.save_custom_only(registries)

    def get_update_packet(self):
        return ClientboundBlockEntityDataPacket.create(self)


PEDESTAL = mod.block(entity=PedestalEntity, transparent=True)


@PEDESTAL.on_use
def place_item(player: Player, world: World, pos: BlockPos, state: BlockState):
    e = world.get_block_entity(pos)
    if isinstance(e, PedestalEntity):
        e.item = player.held_item.copy_with_count(1)
        e.set_changed()
        world.send_block_updated(pos, state, state, 3)


class PedestalState(BlockEntityRenderState):
    item = ItemStackRenderState()
    angle: float = 0


class PedestalRenderer(BlockEntityRenderer[PedestalEntity, PedestalState]):
    def __init__(self, context: BlockEntityRendererProvider.Context):
        self.models = context.item_model_resolver()

    def create_render_state(self):
        return PedestalState()

    def extract_render_state(self, block_entity: PedestalEntity, state: PedestalState, partial_ticks: float, camera_position: Vec3, break_progress):
        super().extract_render_state(block_entity, state, partial_ticks, camera_position, break_progress)
        state.angle = (block_entity.level.game_time + partial_ticks) * 4
        self.models.update_for_top_item(state.item, block_entity.item, ItemDisplayContext.GROUND, block_entity.level, None, 0)

    def submit(self, state: PedestalState, pose, collector, camera):
        pose.push_pose()
        pose.translate(0.5, 1.2, 0.5)
        pose.scale(1.5, 1.5, 1.5)
        pose.rotate_around(Axis.YP.rotation_degrees(state.angle), 0, 0, 0)
        state.item.submit(pose, collector, state.light_coords, OverlayTexture.NO_OVERLAY, 0)
        pose.pop_pose()


block_entity_renderer(PedestalEntity.TYPE, PedestalRenderer)
```

- `get_update_tag` and `get_update_packet` send the saved fields to the client, and `send_block_updated` says that there is something new to send.
- The game draws in two steps. `extract_render_state` copies what it needs from the world, and `submit` draws it.
- `PedestalEntity.TYPE` is made by `mod.block(entity=PedestalEntity)`.

## A projectile of your own

```python
from net.minecraft.core import Registry
from net.minecraft.core.registries import BuiltInRegistries, Registries
from net.minecraft.resources import ResourceKey
from net.minecraft.world.entity import MobCategory
from net.minecraft.world.entity.projectile.throwableitemprojectile import ThrowableItemProjectile
from net.minecraft.client.renderer.entity import ThrownItemRenderer


ROCK_ITEM = mod.item("rock")


class Rock(ThrowableItemProjectile):
    def get_default_item(self):
        return ROCK_ITEM

    def on_hit(self, hit):
        super().on_hit(hit)
        if not self.world.is_client:
            self.world.explosion(self, power=1, break_blocks=False)
            self.discard()


ROCK: EntityType[Rock] = Registry.register(BuiltInRegistries.ENTITY_TYPE, mod.id("rock"), EntityType.Builder.of(Rock, MobCategory.MISC).sized(0.25, 0.25).build(ResourceKey.create(Registries.ENTITY_TYPE, mod.id("rock"))))
entity_renderer(ROCK, ThrownItemRenderer)


@ROCK_ITEM.on_use
def throw_rock(player: Player, stack: ItemStack):
    player.shoot(ROCK, speed=1.5)
    stack.shrink(1)
```

For something that is not alive, `@mod.entity()` above a class that extends `Entity` is enough ([chapter 8](guide/08-creatures.md#things-that-are-not-alive)). A projectile has a parent of its own, so build the type with `EntityType.Builder` like this, and choose who draws it. `ThrownItemRenderer` shows the item, like a snowball.
