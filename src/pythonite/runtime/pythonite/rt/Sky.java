package pythonite.rt;

import net.fabricmc.api.EnvType;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;

/** sky="picture" of a dimension. Only mods that use it get this and the client's Skybox. */
public final class Sky {
    public static ResourceKey<Level> picture(String picture, ResourceKey<Level> dimension) {
        if (FabricLoader.getInstance().getEnvironmentType() == EnvType.CLIENT) Skybox.add(dimension, Mods.id(picture));
        return dimension;
    }
}
