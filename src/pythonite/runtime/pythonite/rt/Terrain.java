package pythonite.rt;

import com.mojang.serialization.MapCodec;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import net.minecraft.core.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.WorldGenRegion;
import net.minecraft.world.level.*;
//#if > 26.3
import net.minecraft.world.level.levelgen.NoiseColumn;
//#end
import net.minecraft.world.level.biome.*;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.*;
import net.minecraft.world.level.levelgen.*;
import net.minecraft.world.level.levelgen.blending.Blender;

/** The land of a dimension that has its own terrain function. */
public final class Terrain extends ChunkGenerator {
    private final MapCodec<Terrain> codec;
    private final Column.Shape shape;
    private boolean complained;

    private Terrain(BiomeSource biomes, MapCodec<Terrain> codec, Column.Shape shape) {
        super(biomes);
        this.codec = codec; this.shape = shape;
    }

    /** Makes the function known to the game under the dimension's name, which its file in data/ uses. */
    public static ResourceKey<Level> register(String name, Column.Shape shape, ResourceKey<Level> dimension) {
        var self = new Object() { MapCodec<Terrain> codec; };
        self.codec = BiomeSource.CODEC.fieldOf("biome_source").xmap(b -> new Terrain(b, self.codec, shape), g -> g.getBiomeSource());
        Registry.register(BuiltInRegistries.CHUNK_GENERATOR, Mods.id(name), self.codec);
        return dimension;
    }

    @Override protected MapCodec<? extends ChunkGenerator> codec() { return codec; }

    private Column column(RandomState random, int min, int height) {
        return new Column(min, height, random.getOrCreateRandomFactory(Mods.id("terrain")).fromHashOf("seed").nextLong());
    }
    private Column run(Column c, int x, int z) {
        c.move(x, z);
        try {
            shape.shape(c);
        } catch (RuntimeException e) {
            if (!complained) Py.LOG.error("The terrain function failed at x=" + x + " z=" + z + ". The land there is left empty.", e);
            complained = true;
        }
        return c;
    }

    private ChunkAccess fill(ChunkAccess chunk, RandomState random) {
        var c = column(random, chunk.getMinY(), chunk.getHeight());
        var floor = chunk.getOrCreateHeightmapUnprimed(Heightmap.Types.OCEAN_FLOOR_WG);
        var surface = chunk.getOrCreateHeightmapUnprimed(Heightmap.Types.WORLD_SURFACE_WG);
        var at = new BlockPos.MutableBlockPos();
        for (int dx = 0; dx < 16; dx++)
            for (int dz = 0; dz < 16; dz++) {
                run(c, chunk.getPos().getMinBlockX() + dx, chunk.getPos().getMinBlockZ() + dz);
                for (int i = 0; i < c.blocks.length; i++) {
                    var s = c.blocks[i];
                    if (s.isAir()) continue;
                    int y = c.bottom + i;
                    chunk.setBlockState(at.set(c.x, y, c.z), s, 0);
                    floor.update(dx, y, dz, s);
                    surface.update(dx, y, dz, s);
                }
            }
        return chunk;
    }

//#if < 26.3
    @Override public CompletableFuture<ChunkAccess> fillFromNoise(Blender blender, RandomState random, StructureManager structures, ChunkAccess chunk) {
        return CompletableFuture.completedFuture(fill(chunk, random));
    }
    @Override public void applyCarvers(WorldGenRegion region, long seed, RandomState random, BiomeManager biomes, StructureManager structures, ChunkAccess chunk) { }
    @Override public void buildSurface(WorldGenRegion region, StructureManager structures, RandomState random, ChunkAccess chunk) { }
    @Override public void addDebugScreenInfo(List<String> out, RandomState random, BlockPos pos) { }
//#end
//#if == 26.3
    @Override public CompletableFuture<ChunkAccess> buildTerrain(ChunkAccess chunk, Blender blender, RandomState random, StructureManager structures, BiomeManager biomes, WorldGenRegion region, Set<Holder<Biome>> around) {
        return CompletableFuture.completedFuture(fill(chunk, random));
    }
    @Override public void addDebugScreenInfo(List<String> out, RandomState random, BlockPos pos, net.minecraft.world.level.levelgen.densityfunction.SamplerContext context) { }
//#end
//#if > 26.3
    @Override public CompletableFuture<ChunkAccess> buildTerrain(ChunkAccess chunk, Blender blender, RandomState random, StructureManager structures, WorldGenRegion region, Set<Holder<Biome>> around) {
        return CompletableFuture.completedFuture(fill(chunk, random));
    }
    @Override public void addDebugScreenInfo(java.util.function.BiConsumer<String, String> out, RandomState random, BlockPos pos, net.minecraft.world.level.levelgen.densityfunction.SamplerContext context) { }
//#end

    /** The first animals, as in the game's own worlds. */
    @Override public void spawnOriginalMobs(WorldGenRegion region) {
        var center = region.getCenter();
        var random = new WorldgenRandom(new LegacyRandomSource(RandomSupport.generateUniqueSeed()));
        random.setDecorationSeed(region.getSeed(), center.getMinBlockX(), center.getMinBlockZ());
        var at = center.getWorldPosition().atY(region.getMaxY());
//#if < 26.3
        NaturalSpawner.spawnMobsForChunkGeneration(region, region.getBiome(at), center, random);
//#else
        NaturalSpawner.spawnMobsForChunkGeneration(region, at, center, random);
//#end
    }

    @Override public int getMinY() { return -64; }
    @Override public int getGenDepth() { return 384; }
    @Override public int getSeaLevel() { return 63; }

//#if < 26.4
    @Override public int getBaseHeight(int x, int z, Heightmap.Types type, LevelHeightAccessor level, RandomState random) {
        var c = run(column(random, level.getMinY(), level.getHeight()), x, z);
        for (int i = c.blocks.length - 1; i >= 0; i--)
            if (type.isOpaque().test(c.blocks[i])) return c.bottom + i + 1;
        return c.bottom;
    }
//#end
    @Override public NoiseColumn getBaseColumn(int x, int z, LevelHeightAccessor level, RandomState random) {
        var c = run(column(random, level.getMinY(), level.getHeight()), x, z);
//#if < 26.4
        return new NoiseColumn(c.bottom, c.blocks);
//#else
        var column = new NoiseColumn(c.bottom, c.blocks.length);       // here it only knows solid, fluid and air
        for (int i = 0; i < c.blocks.length; i++)
            if (!c.blocks[i].getFluidState().isEmpty()) column.setFluid(i, c.blocks[i]);
            else if (!c.blocks[i].isAir()) column.setSolid(i);
        return column;
//#end
    }
}
