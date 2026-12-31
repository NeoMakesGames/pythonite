package pythonite.rt;

import java.util.*;
import net.minecraft.network.chat.Component;
import net.minecraft.world.Container;
import net.minecraft.world.SimpleContainer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.entity.BlockEntity;

/** What a @mod.container function gets. The function runs on both sides: once to place the slots, then on the
 *  player's computer to draw, and on the server when a button is pressed. Positions are pixels from the window's
 *  top left corner; the window is 176 wide. */
public final class Menu {
    static final int BUILD = 0, DRAW = 1, CLICK = 2;
    /** The player who has it open. */
    public final Player player;
    /** The block entity it was opened for, or None. */
    public final BlockEntity target;

    final int mode;
    final EasyContainer box;        // BUILD: where the slots go
    int clicked = -1, bottom = 18;
    boolean hit;
    final List<Shown> shown = new ArrayList<>();
    private final Map<Container, Container> copies = new IdentityHashMap<>();

    /** One thing to draw: a text, a bar or a button. */
    record Shown(int kind, Component text, int x, int y, int width, int height, double amount, int color, boolean enabled) {
        static final int TEXT = 0, BAR = 1, BUTTON = 2;
        int id() { return Menu.id(x, y); }
    }

    Menu(int mode, Player player, BlockEntity target, EasyContainer box) { this.mode = mode; this.player = player; this.target = target; this.box = box; }

    /** A button is known by its place, so both sides mean the same one even when other things appear or disappear. */
    static int id(int x, int y) { return ((y & 0x7FFF) << 16) | (x & 0xFFFF); }

    /** A slot that shows one place of a Storage: menu.slot(box.items, 0, x=80, y=35). */
    public void slot(Container items, int index, int x, int y, @Opt("false") boolean output, @Opt("null") ItemLike only) {
        bottom = Math.max(bottom, y + 17);
        if (mode != BUILD) return;
        if (index < 0 || index >= items.getContainerSize()) throw new IndexOutOfBoundsException("slot " + index + " of " + items.getContainerSize() + " does not exist");
        box.add(seen(items), index, x, y, output, only);
    }
    /** A grid of slots, row by row. count=-1 takes all from first on. */
    public void slots(Container items, int x, int y, @Opt("0") int first, @Opt("-1") int count, @Opt("9") int columns, @Opt("false") boolean output, @Opt("null") ItemLike only) {
        int n = count < 0 ? items.getContainerSize() - first : count;
        for (int i = 0; i < n; i++) slot(items, first + i, x + i % columns * 18, y + i / columns * 18, output, only);
    }
    /** The player's computer gets its own copy to show: the server sends what is in the slots. */
    private Container seen(Container items) {
        if (!player.level().isClientSide()) return items;
        return copies.computeIfAbsent(items, c -> new SimpleContainer(c.getContainerSize()));
    }
    /** Writes text. */
    public void text(Component text, int x, int y, @Opt("0x404040") int color) {
        bottom = Math.max(bottom, y + 9);
        if (mode == DRAW) shown.add(new Shown(Shown.TEXT, text, x, y, 0, 9, 0, color, true));
    }
    /** A bar that is filled by amount, from 0 to 1. */
    public void bar(double amount, int x, int y, @Opt("60") int width, @Opt("6") int height, @Opt("0x3FA34D") int color) {
        bottom = Math.max(bottom, y + height + 1);
        if (mode == DRAW) shown.add(new Shown(Shown.BAR, null, x, y, width, height, amount, color, true));
    }
    /** A button. True when the player has just pressed it; that happens on the server. */
    public boolean button(Component text, int x, int y, @Opt("50") int width, @Opt("18") int height, @Opt("true") boolean enabled) {
        bottom = Math.max(bottom, y + height);
        if (mode == DRAW) shown.add(new Shown(Shown.BUTTON, text, x, y, width, height, 0, 0, enabled));
        if (mode != CLICK || !enabled || clicked != id(x, y)) return false;
        clicked = -1;       // one press is for one button
        hit = true;
        return true;
    }
}
