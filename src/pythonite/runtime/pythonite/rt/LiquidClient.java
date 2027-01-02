package pythonite.rt;

import net.fabricmc.fabric.api.client.render.fluid.v1.FluidRenderingRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.renderer.block.FluidModel;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.registries.BuiltInRegistries;

/** How mod.liquid(...) looks on the player's computer. */
public final class LiquidClient {
    /** view is the colour, with its see-through part, that fills the screen while your head is in the liquid. */
    public static void show(String name, String still, String flowing, int view) {
        var block = (EasyLiquid) BuiltInRegistries.BLOCK.getValue(Mods.id(name));
        var model = new FluidModel.Unbaked(new Material(Mods.id(still)), new Material(Mods.id(flowing)), null, null);
//#if < 26.4
        var fluid = block.still();
        FluidRenderingRegistry.register(fluid.getSource(), fluid.getFlowing(), model);
//#else
        FluidRenderingRegistry.register(block.still(), model);
//#end
//#if < 26.4
        HudElementRegistry.addFirst(Mods.id(name + "_view"), (g, t) -> tint(g, block, view));
//#else
        HudElementRegistry.addFirst(Mods.id(name + "_view"), g -> tint(g, block, view));
//#end
    }
    private static void tint(GuiGraphicsExtractor g, EasyLiquid block, int view) {
        var player = Minecraft.getInstance().player;
        if (player != null && player.isEyeInFluid(block.tag)) g.fill(0, 0, g.guiWidth(), g.guiHeight(), view);
    }
}
