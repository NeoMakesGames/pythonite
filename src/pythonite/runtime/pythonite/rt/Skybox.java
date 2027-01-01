package pythonite.rt;

import com.mojang.blaze3d.vertex.DefaultVertexFormat;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.blaze3d.vertex.PoseStack;
import java.util.*;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.rendertype.RenderSetup;
import net.minecraft.client.renderer.rendertype.RenderType;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;

/**
 * A dimension's own sky: a picture around the player (client only). It is drawn as a very large ball that is
 * behind the land but in front of the game's sky, without fog.
 */
final class Skybox {
    private static final Map<ResourceKey<Level>, RenderType> SKIES = new HashMap<>();
    private static final int AROUND = 48, DOWN = 24;

    static void add(ResourceKey<Level> dimension, Identifier picture) {
        if (SKIES.isEmpty()) LevelRenderEvents.COLLECT_SUBMITS.register(context -> {
            var level = Minecraft.getInstance().level;
            var type = level == null ? null : SKIES.get(level.dimension());
            if (type == null) return;
            // past the corners of what is loaded, and well before the farthest the camera sees
            float r = Math.max(400, Minecraft.getInstance().options.getEffectiveRenderDistance() * 16 * 1.6f);
            context.submitNodeCollector().submitCustomGeometry(new PoseStack(), type, (pose, out) -> {
                for (int i = 0; i < AROUND; i++)
                    for (int j = 0; j < DOWN; j++) {
                        corner(pose, out, r, i, j); corner(pose, out, r, i, j + 1);
                        corner(pose, out, r, i + 1, j + 1); corner(pose, out, r, i + 1, j);
                    }
            });
        });
        SKIES.put(dimension, type(picture));
    }

    // The middle of the picture is north, and it goes on to the east to the right.
    private static void corner(PoseStack.Pose pose, VertexConsumer out, float r, int i, int j) {
        double around = (i / (double) AROUND - 0.5) * 2 * Math.PI, down = j / (double) DOWN * Math.PI;
        out.addVertex(pose, (float) (r * Math.sin(down) * Math.sin(around)), (float) (r * Math.cos(down)), (float) (-r * Math.sin(down) * Math.cos(around)))
            .setUv(i / (float) AROUND, j / (float) DOWN).setColor(255, 255, 255, 255);
    }

    private static RenderType type(Identifier picture) {
//#if < 26.2
        var builder = com.mojang.blaze3d.pipeline.RenderPipeline.builder(net.minecraft.client.renderer.RenderPipelines.MATRICES_PROJECTION_SNIPPET)
            .withSampler("Sampler0")
            .withVertexFormat(DefaultVertexFormat.POSITION_TEX_COLOR, com.mojang.blaze3d.vertex.VertexFormat.Mode.QUADS)
            .withDepthStencilState(new com.mojang.blaze3d.pipeline.DepthStencilState(com.mojang.blaze3d.pipeline.DepthStencilState.DEFAULT.depthTest(), true))
            .withColorTargetState(com.mojang.blaze3d.pipeline.ColorTargetState.DEFAULT);
//#end
//#if == 26.2
        var builder = com.mojang.blaze3d.pipeline.RenderPipeline.builder(net.minecraft.client.renderer.RenderPipelines.GLOBALS_SNIPPET)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.MATRICES_PROJECTION)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.SAMPLER0)
            .withVertexBinding(0, DefaultVertexFormat.POSITION_TEX_COLOR)
            .withPrimitiveTopology(com.mojang.blaze3d.PrimitiveTopology.QUADS)
            .withDepthStencilState(new com.mojang.blaze3d.pipeline.DepthStencilState(com.mojang.blaze3d.pipeline.DepthStencilState.DEFAULT.depthTest(), true))
            .withColorTargetState(com.mojang.blaze3d.pipeline.ColorTargetState.DEFAULT);
//#end
//#if == 26.3
        var builder = com.mojang.renderpearl.api.pipeline.RenderPipeline.builder(net.minecraft.client.renderer.RenderPipelines.GLOBALS_SNIPPET)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.PROJECTION)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.DYNAMIC_TRANSFORMS)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.SAMPLER0)
            .withVertexBinding(0, DefaultVertexFormat.POSITION_TEX_COLOR)
            .withPrimitiveTopology(com.mojang.renderpearl.api.pipeline.PrimitiveTopology.QUADS)
            .withDepthStencilState(new com.mojang.renderpearl.api.pipeline.DepthStencilState(com.mojang.renderpearl.api.pipeline.DepthStencilState.DEFAULT.depthTest(), true))
            .withColorTargetState(com.mojang.renderpearl.api.pipeline.ColorTargetState.DEFAULT);
//#end
//#if > 26.3
        var builder = com.mojang.blaze3d.pipeline.RenderPipeline.builder(net.minecraft.client.renderer.pipeline.RenderPipelines.GLOBALS_SNIPPET)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.PROJECTION)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.DYNAMIC_TRANSFORMS)
            .withBindGroupLayout(net.minecraft.client.renderer.BindGroupLayouts.SAMPLER0)
            .withVertexBinding(0, DefaultVertexFormat.POSITION_TEX_COLOR)
            .withPrimitiveTopology(com.mojang.renderpearl.api.pipeline.PrimitiveTopology.QUADS)
            .withDepthStencilState(new com.mojang.renderpearl.api.pipeline.DepthStencilState(com.mojang.renderpearl.api.pipeline.DepthStencilState.DEFAULT.depthTest(), true))
            .withColorTargetState(com.mojang.renderpearl.api.pipeline.ColorTargetState.DEFAULT);
//#end
        var pipeline = builder.withLocation(Mods.id("pipeline/skybox")).withVertexShader("core/position_tex_color").withFragmentShader("core/position_tex_color").withCull(false).build();
//#if < 26.4
        var setup = RenderSetup.builder(pipeline);
//#else
        var setup = RenderSetup.builder(stage -> pipeline);
//#end
        return RenderType.create("pythonite_skybox", setup.withTexture("Sampler0", picture).createRenderSetup());
    }
}
