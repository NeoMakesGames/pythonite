package pythonite.rt;

import java.util.ArrayList;
import java.util.List;
import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** The window of a @mod.container on the player's screen. It runs the container function for every picture. */
public final class MenuScreen extends AbstractContainerScreen<EasyContainer> {
    private List<Menu.Shown> shown = new ArrayList<>();

    private MenuScreen(EasyContainer menu, Inventory inventory, Component title) {
        super(menu, inventory, title, EasyContainer.WIDTH, menu.height);
        inventoryLabelY = menu.inventoryY - 11;
    }

    public static void register(EasyContainer.Kind kind) {
        // Minecraft 26.4 wants another object for each menu; a lambda that uses `kind` is one.
        EasyClient.menu_screen(kind.type, (EasyContainer menu, Inventory inventory, Component title) -> {
            java.util.Objects.requireNonNull(kind);
            return new MenuScreen(menu, inventory, title);
        });
    }

    private int mouseX() { var m = Minecraft.getInstance(); return (int) m.mouseHandler.getScaledXPos(m.getWindow()); }
    private int mouseY() { var m = Minecraft.getInstance(); return (int) m.mouseHandler.getScaledYPos(m.getWindow()); }

    private boolean over(Menu.Shown s, double x, double y) {
        return x >= leftPos + s.x() && x < leftPos + s.x() + s.width() && y >= topPos + s.y() && y < topPos + s.y() + s.height();
    }

    @Override
//#if < 26.4
    public void extractBackground(GuiGraphicsExtractor g, int mx, int my, float a) {
        super.extractBackground(g, mx, my, a);
//#else
    public void extractBackground(GuiGraphicsExtractor g) {
        super.extractBackground(g);
        int mx = mouseX(), my = mouseY();
//#end
        int x = leftPos, y = topPos, w = imageWidth, h = imageHeight;
        g.fill(x - 1, y - 1, x + w + 1, y + h + 1, 0xFF000000);
        bevel(g, x, y, w, h, 0xFFC6C6C6, 0xFFFFFFFF, 0xFF555555);
        for (var slot : menu.slots) bevel(g, x + slot.x - 1, y + slot.y - 1, 18, 18, 0xFF8B8B8B, 0xFF373737, 0xFFFFFFFF);
        shown = menu.look();
        var font = Minecraft.getInstance().font;
        for (var s : shown) {
            int left = x + s.x(), top = y + s.y();
            if (s.kind() == Menu.Shown.TEXT) g.text(font, s.text(), left, top, 0xFF000000 | s.color(), false);
            else if (s.kind() == Menu.Shown.BAR) {
                bevel(g, left - 1, top - 1, s.width() + 2, s.height() + 2, 0xFF8B8B8B, 0xFF373737, 0xFFFFFFFF);
                g.fill(left, top, left + (int) Math.round(s.width() * Math.max(0, Math.min(1, s.amount()))), top + s.height(), 0xFF000000 | s.color());
            } else {
                boolean on = s.enabled() && over(s, mx, my);
                g.fill(left, top, left + s.width(), top + s.height(), 0xFF000000);
                bevel(g, left + 1, top + 1, s.width() - 2, s.height() - 2, !s.enabled() ? 0xFF4A4A4A : on ? 0xFF7A85C0 : 0xFF707070, !s.enabled() ? 0xFF4A4A4A : 0xFFAAAAAA, 0xFF404040);
                g.centeredText(font, s.text(), left + s.width() / 2, top + (s.height() - 8) / 2, !s.enabled() ? 0xFFA0A0A0 : 0xFFFFFFFF);
            }
        }
    }

    /** A box with a light edge at the top and left, and a dark one at the bottom and right. */
    private static void bevel(GuiGraphicsExtractor g, int x, int y, int w, int h, int inside, int first, int last) {
        g.fill(x, y, x + w, y + h, inside);
        g.fill(x, y, x + w - 1, y + 1, first);
        g.fill(x, y, x + 1, y + h - 1, first);
        g.fill(x + 1, y + h - 1, x + w, y + h, last);
        g.fill(x + w - 1, y + 1, x + w, y + h, last);
    }

    @Override public boolean mouseClicked(MouseButtonEvent event, boolean doubled) {
        if (event.button() == InputConstants.MOUSE_BUTTON_LEFT)   // its number differs: 0 before 26.3, then 1
            for (var s : shown)
                if (s.kind() == Menu.Shown.BUTTON && s.enabled() && over(s, event.x(), event.y())) {
                    AbstractWidget.playButtonClickSound(Minecraft.getInstance().getSoundManager());
                    Minecraft.getInstance().gameMode.handleInventoryButtonClick(menu.containerId, s.id());
                    return true;
                }
        return super.mouseClicked(event, doubled);
    }
}
