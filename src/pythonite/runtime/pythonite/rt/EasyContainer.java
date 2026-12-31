package pythonite.rt;

import java.util.Optional;
import net.fabricmc.fabric.api.menu.v1.ExtendedMenuProvider;
import net.fabricmc.fabric.api.menu.v1.ExtendedMenuType;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.Container;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.MenuType;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.entity.BlockEntity;

/** The window of items behind a @mod.container function, one for each player who has it open. */
public final class EasyContainer extends AbstractContainerMenu {
    public interface Body { void call(Menu menu); }

    /** What @mod.container makes: CRUSHER.open(player, pos). */
    public static final class Kind {
        final Component title;
        final Body body;
        final Class<?> wants;           // the block entity class it is for, or null
        public ExtendedMenuType<EasyContainer, Optional<BlockPos>> type;

        private Kind(Component title, Class<?> wants, Body body) { this.title = title; this.wants = wants; this.body = body; }

        /** Opens it for a player. */
        public void open(Player player) { show(player, null); }
        /** Opens it for the block entity at a position. */
        public void open(Player player, BlockPos pos) {
            var at = player.level().getBlockEntity(pos);
            if (at == null) throw new IllegalArgumentException("there is no block entity at " + pos.toShortString());
            show(player, at);
        }
        /** Opens it for a block entity. */
        public void open(Player player, BlockEntity target) { show(player, target); }

        private void show(Player player, BlockEntity target) {
            if (!(player instanceof ServerPlayer p)) return;
            if (wants != null && !wants.isInstance(target))
                throw new IllegalArgumentException("this container is for a " + wants.getSimpleName() + ": open(player, pos) with the position of one");
            p.openMenu(new ExtendedMenuProvider<Optional<BlockPos>>() {
                @Override public Optional<BlockPos> getScreenOpeningData(ServerPlayer who) { return Optional.ofNullable(target).map(BlockEntity::getBlockPos); }
                @Override public Component getDisplayName() { return title; }
                @Override public AbstractContainerMenu createMenu(int id, Inventory inventory, Player who) { return new EasyContainer(Kind.this, id, inventory, target); }
            });
        }
    }

    public static Kind register(String name, Component title, Class<?> wants, Body body) {
        var kind = new Kind(title, wants, body);
        kind.type = new ExtendedMenuType<>((id, inventory, at) -> new EasyContainer(kind, id, inventory, at.map(inventory.player.level()::getBlockEntity).orElse(null)),
            ByteBufCodecs.optional(BlockPos.STREAM_CODEC));
        Registry.register(BuiltInRegistries.MENU, Mods.id(name), kind.type);
        return kind;
    }

    /** A slot that may refuse items. */
    private static final class Place extends Slot {
        private final boolean output; private final ItemLike only;
        Place(Container c, int index, int x, int y, boolean output, ItemLike only) {
//#if < 26.4
            super(c, index, x, y);
//#else
            super(c, index, x, y, Slot.Section.CONTAINER);
//#end
            this.output = output; this.only = only;
        }
        @Override public boolean mayPlace(ItemStack s) { return !output && (only == null || s.getItem() == only.asItem()); }
    }

    public static final int WIDTH = 176;
    final Kind kind;
    final Player player;
    final BlockEntity target;
    /** Slots of the mod; the player's own 36 come after them. */
    public final int own;
    /** Where the player's own slots start, and how high the window is. */
    public final int inventoryY, height;

    private EasyContainer(Kind kind, int id, Inventory inventory, BlockEntity target) {
        super(kind.type, id);
        this.kind = kind; this.player = inventory.player; this.target = target;
        var menu = new Menu(Menu.BUILD, player, target, this);
        kind.body.call(menu);
        own = slots.size();
        inventoryY = menu.bottom + 14;
        height = inventoryY + 82;
        addStandardInventorySlots(inventory, 8, inventoryY);
    }

    void add(Container c, int index, int x, int y, boolean output, ItemLike only) { addSlot(new Place(c, index, x, y, output, only)); }

    /** What the player's computer draws now. */
    java.util.List<Menu.Shown> look() {
        var menu = new Menu(Menu.DRAW, player, target, this);
        if (stillThere()) kind.body.call(menu);
        return menu.shown;
    }

    private boolean stillThere() { return target == null || !target.isRemoved(); }

    @Override public boolean clickMenuButton(Player who, int id) {
        if (!stillThere()) return false;
        var menu = new Menu(Menu.CLICK, who, target, this);
        menu.clicked = id;
        kind.body.call(menu);
        return menu.hit;
    }

    @Override public boolean stillValid(Player who) { return target == null || Container.stillValidBlockEntity(target, who); }

    /** Shift-click: from the mod's slots to the player, and from the player into any slot that takes it. */
    @Override public ItemStack quickMoveStack(Player who, int index) {
        var slot = slots.get(index);
        if (!slot.hasItem()) return ItemStack.EMPTY;
        var stack = slot.getItem().copy();
        var before = stack.copy();
        int hotbar = own + 27, end = own + 36;
        if (index < own) move(stack, own, end, true);
        else {
            move(stack, 0, own, false);
            if (stack.getCount() == before.getCount()) {       // nothing took it: between hotbar and the rest
                if (index < hotbar) move(stack, hotbar, end, false); else move(stack, own, hotbar, false);
            }
        }
        if (stack.getCount() == before.getCount()) return ItemStack.EMPTY;
        slot.setByPlayer(stack.isEmpty() ? ItemStack.EMPTY : stack);
        slot.onTake(who, before);
        return before;
    }

    /** Fills stacks of the same item first, then empty slots, and only slots that take the item. */
    private void move(ItemStack stack, int from, int to, boolean backwards) {
        for (boolean empty : new boolean[] { false, true })
            for (int i = 0; i < to - from && !stack.isEmpty(); i++) {
                var s = slots.get(backwards ? to - 1 - i : from + i);
                var there = s.getItem();
                if (there.isEmpty() != empty || !s.mayPlace(stack) || !empty && !ItemStack.isSameItemSameComponents(there, stack)) continue;
                int n = Math.min(stack.getCount(), s.getMaxStackSize(stack) - there.getCount());
                if (n <= 0) continue;
                if (empty) s.setByPlayer(stack.split(n));
                else { there.grow(n); stack.shrink(n); s.setChanged(); }
            }
    }
}
