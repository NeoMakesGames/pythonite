package pythonite.rt;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.Arrays;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.world.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.*;
import net.minecraft.world.item.component.ItemContainerContents;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;

/** Slots for items. With 9, 18, 27, 36, 45 or 54 of them players can open it like a chest;
 *  any other number is for a @mod.container. */
public class Storage extends SimpleContainer {
    public static final Codec<Storage> CODEC = RecordCodecBuilder.create(i -> i.group(
        Codec.INT.fieldOf("size").forGetter(SimpleContainer::getContainerSize),
        ItemContainerContents.CODEC.fieldOf("items").forGetter(s -> ItemContainerContents.fromItems(s.getItems()))
    ).apply(i, (n, items) -> { var s = new Storage(n); items.copyInto(s.getItems()); return s; }));
    private BlockEntity owner;

    public Storage(int slots) {
        super(slots);
        if (slots < 1 || slots > 256) throw new IllegalArgumentException("a Storage needs 1 to 256 slots, not " + slots);
    }
    /** Shows it to a player as a chest screen. */
    public void open(Player player, Component title) {
        int rows = getContainerSize() / 9;
        if (rows < 1 || rows > 6 || getContainerSize() % 9 != 0) throw new IllegalArgumentException("only a Storage with 9, 18, 27, 36, 45 or 54 slots opens as a chest, not one with " + getContainerSize() + "; show it with a @mod.container");
        MenuType<?> type = Arrays.<MenuType<?>>asList(MenuType.GENERIC_9x1, MenuType.GENERIC_9x2, MenuType.GENERIC_9x3, MenuType.GENERIC_9x4, MenuType.GENERIC_9x5, MenuType.GENERIC_9x6).get(rows - 1);
        player.openMenu(new SimpleMenuProvider((id, inv, p) -> new ChestMenu(type, id, inv, this, rows), title));
    }
    @Override public void setChanged() { super.setChanged(); if (owner != null) owner.setChanged(); }
    @Override public boolean stillValid(Player p) { return owner == null || Container.stillValidBlockEntity(owner, p); }
    // Used by saved[Storage] fields in block entities.
    public void own(BlockEntity e) { owner = e; }
    public void load(Storage from) { for (int i = 0; i < Math.min(getContainerSize(), from.getContainerSize()); i++) getItems().set(i, from.getItem(i)); }
    public void spill(Level l, BlockPos p) { Containers.dropContents(l, p, this); }
}
