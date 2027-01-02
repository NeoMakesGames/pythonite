package pythonite.rt;

import java.util.*;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.*;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.*;
import net.fabricmc.fabric.api.client.screen.v1.Screens;
import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.*;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.*;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.player.LocalPlayer;
//#if < 26.4
import net.minecraft.client.renderer.RenderPipelines;
//#else
import net.minecraft.client.gui.GuiPipeline;
//#end
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

/** Easy helpers for the player's own screen: HUD, screens, keys. */
public final class EasyClient {
    static final class ClientClock extends Clock {
        @Override void execute(Runnable r) { Minecraft.getInstance().execute(r); }
        @Override boolean mine() { return Minecraft.getInstance().isSameThread(); }
    }
    public static void init() {
        var c = new ClientClock(); Clock.client = c;
        ClientTickEvents.END_CLIENT_TICK.register(m -> c.tick());
        PenRenderer.init();
    }
    // ---- used by generated code ---------------------------------------
    private static KeyMapping.Category category;
    public interface Key { void call(LocalPlayer player); }
    public static KeyMapping key(String name, int code, boolean hold, Key action) {
        if (category == null) category = KeyMapping.Category.register(Mods.id("keys"));
//#if < 26.3
        var k = KeyMappingHelper.registerKeyMapping(new KeyMapping("key." + Mods.MOD + "." + name, InputConstants.Type.KEYSYM, code, category));
//#else
        var k = KeyMappingHelper.registerKeyMapping(new KeyMapping("key." + Mods.MOD + "." + name, InputConstants.Type.KEYBOARD, code, category));
//#end
        var safe = new Clock.Safe("A @mod.key function");
        ClientTickEvents.END_CLIENT_TICK.register(m -> {
            if (m.player == null) return;
            try {
                if (hold) { if (k.isDown()) action.call(m.player); } else while (k.consumeClick()) action.call(m.player);
            } catch (Throwable t) { safe.failed(t); }
        });
        return k;
    }
    public interface Hud { void call(GuiGraphicsExtractor gui, LocalPlayer player); }
    public static void hud(String name, Hud hud) {
        var safe = new Clock.Safe("A @mod.hud function");
        Hud h = (gui, player) -> { try { hud.call(gui, player); } catch (Throwable t) { safe.failed(t); } };
//#if < 26.4
        HudElementRegistry.addLast(Mods.id(name), (g, t) -> { var p = Minecraft.getInstance().player; if (p != null) h.call(g, p); });
//#else
        HudElementRegistry.addLast(Mods.id(name), g -> { var p = Minecraft.getInstance().player; if (p != null) h.call(g, p); });
//#end
    }
    public interface Tick { void call(LocalPlayer player); }
    public static void everyTick(int n, Tick t) {
        int[] i = {0};
        var safe = new Clock.Safe("A @mod.every function");
        ClientTickEvents.END_CLIENT_TICK.register(m -> { if (m.player != null && i[0]++ % n == 0) try { t.call(m.player); } catch (Throwable e) { safe.failed(e); } });
    }
    public interface Handler { void call(LocalPlayer player, Object[] args); }
    public static void receive(Net.Channel c, Handler h) { ClientPlayNetworking.registerGlobalReceiver(c.type, (p, ctx) -> h.call(ctx.player(), p.args())); }
    public static void send(Net.Channel c, Object... args) { ClientPlayNetworking.send(c.packet(args)); }

    // ---- functions ----------------------------------------------------
//#if < 26.2
    public static void open_screen(Screen s) { Minecraft.getInstance().setScreen(s); }
    public static void close_screen() { Minecraft.getInstance().setScreen(null); }
//#else
    public static void open_screen(Screen s) { Minecraft.getInstance().gui.setScreen(s); }
    public static void close_screen() { Minecraft.getInstance().gui.setScreen(null); }
//#end
    /** Says how an entity you registered yourself is drawn: entity_renderer(ROCK, ThrownItemRenderer). */
    public static <T extends net.minecraft.world.entity.Entity> void entity_renderer(net.minecraft.world.entity.EntityType<? extends T> type, net.minecraft.client.renderer.entity.EntityRendererProvider<T> renderer) {
//#if < 26.4
        net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry.register(type, renderer);
//#else
        net.minecraft.client.renderer.entity.EntityRenderers.register(net.minecraft.client.core.registries.BuiltInClientRegistries.ENTITY_RENDERER, type, renderer);
//#end
    }
    /** Says how a block entity is drawn on top of its block: block_entity_renderer(PEDESTAL.entity_type, PedestalRenderer). */
    public static <T extends net.minecraft.world.level.block.entity.BlockEntity, S extends net.minecraft.client.renderer.blockentity.state.BlockEntityRenderState> void block_entity_renderer(net.minecraft.world.level.block.entity.BlockEntityType<? extends T> type, net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider<T, S> renderer) {
//#if < 26.4
        net.minecraft.client.renderer.blockentity.BlockEntityRenderers.register(type, renderer);
//#else
        net.minecraft.client.renderer.blockentity.BlockEntityRenderers.register((net.minecraft.core.WritableRegistry<net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider<?, ?>>) net.minecraft.client.core.registries.BuiltInClientRegistries.BLOCK_ENTITY_RENDERER, type, renderer);
//#end
    }
    /** Says which screen belongs to a menu you registered yourself: menu_screen(TRASH_MENU, TrashScreen). */
    public static <M extends net.minecraft.world.inventory.AbstractContainerMenu, U extends Screen & net.minecraft.client.gui.screens.inventory.MenuAccess<M>> void menu_screen(net.minecraft.world.inventory.MenuType<? extends M> type, net.minecraft.client.gui.screens.MenuScreens.ScreenConstructor<M, U> screen) {
//#if < 26.4
        net.minecraft.client.gui.screens.MenuScreens.register(type, screen);
//#else
        net.minecraft.client.gui.screens.MenuScreens.register((net.minecraft.core.WritableRegistry<net.minecraft.client.gui.screens.MenuScreens.ScreenConstructor<?, ?>>) net.minecraft.client.core.registries.BuiltInClientRegistries.MENU_SCREEN, type, screen);
//#end
    }
    public static Minecraft minecraft() { return Minecraft.getInstance(); }

    // ---- drawing ------------------------------------------------------
    /** Colours without transparency (0xRRGGBB) are drawn solid. */
    private static int col(int c) { return (c & 0xFF000000) == 0 ? c | 0xFF000000 : c; }
    /** Width of the screen, in GUI pixels. */
    public static int get_width(GuiGraphicsExtractor g) { return g.guiWidth(); }
    /** Height of the screen, in GUI pixels. */
    public static int get_height(GuiGraphicsExtractor g) { return g.guiHeight(); }
    /** Draws text. */
    public static void text(GuiGraphicsExtractor g, Component text, int x, int y, @Opt("0xFFFFFF") int color, @Opt("true") boolean shadow) { g.text(Minecraft.getInstance().font, text, x, y, col(color), shadow); }
    /** Draws text centred on x. */
    public static void centered(GuiGraphicsExtractor g, Component text, int x, int y, @Opt("0xFFFFFF") int color) { g.centeredText(Minecraft.getInstance().font, text, x, y, col(color)); }
    /** How wide a text will be. */
    public static int text_width(GuiGraphicsExtractor g, String text) { return Minecraft.getInstance().font.width(text); }
    /** Draws a filled rectangle. */
    public static void rect(GuiGraphicsExtractor g, int x, int y, int width, int height, int color) { g.fill(x, y, x + width, y + height, col(color)); }
    /** Draws a picture: gui.image(mod.id("textures/gui/logo.png"), 5, 5, 16, 16). */
//#if < 26.4
    public static void image(GuiGraphicsExtractor g, Identifier texture, int x, int y, int width, int height) { g.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, 0f, 0f, width, height, width, height); }
//#else
    public static void image(GuiGraphicsExtractor g, Identifier texture, int x, int y, int width, int height) { g.blit(GuiPipeline.TEXTURED, texture, x, y, 0f, 0f, width, height, width, height); }
//#end
    /** Draws a bar that is filled by amount, from 0 to 1. */
    public static void bar(GuiGraphicsExtractor g, int x, int y, int width, int height, double amount, int color) {
        g.fill(x - 1, y - 1, x + width + 1, y + height + 1, 0xFF000000);
        g.fill(x, y, x + (int) Math.round(width * Math.max(0, Math.min(1, amount))), y + height, col(color));
    }
    /** Where the mouse is, in GUI pixels. */
    public static int get_mouse_x(GuiGraphicsExtractor g) { var m = Minecraft.getInstance(); return (int) m.mouseHandler.getScaledXPos(m.getWindow()); }
    /** Where the mouse is, in GUI pixels. */
    public static int get_mouse_y(GuiGraphicsExtractor g) { var m = Minecraft.getInstance(); return (int) m.mouseHandler.getScaledYPos(m.getWindow()); }
    // ---- screens ------------------------------------------------------
    /** Write this in your own screen to draw on it: def draw(self, gui). */
    public static void draw(Screen s, GuiGraphicsExtractor gui) {}
    /** Adds a button that calls a function. */
    public static Button button(Screen s, Component text, int x, int y, int width, int height, Fn.A0 on_click) {
        var b = Button.builder(text, x0 -> on_click.call()).bounds(x, y, width, height).build(); Screens.getWidgets(s).add(b); return b;
    }
    /** Adds a box to type in. Its text is box.value. */
    public static EditBox text_box(Screen s, int x, int y, int width, int height, @Opt("\"\"") String text) {
        var e = new EditBox(Minecraft.getInstance().font, x, y, width, height, Component.empty()); e.setMaxLength(1024); e.setValue(text); Screens.getWidgets(s).add(e); return e;
    }
}
