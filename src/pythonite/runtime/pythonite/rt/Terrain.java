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
    private Land[] lands;       // one for each biome of Regions
    private int sea = 63;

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

    /** A dimension whose biomes each shape their own land. Its file in data/ lists the biomes, in the same order. */
    public static ResourceKey<Level> lands(String name, Regions.Plan plan, ResourceKey<Level> dimension, Land... lands) {
        Regions.listen();
        var self = new Object() { MapCodec<Terrain> codec; };
        self.codec = Biome.CODEC.listOf().fieldOf("biomes").xmap(b -> {
            var made = new Terrain(new Regions(b, plan, lands), self.codec, null);
            made.lands = lands;
            made.sea = plan.sea();
            return made;
        }, g -> ((Regions) g.getBiomeSource()).biomes);
        Registry.register(BuiltInRegistries.CHUNK_GENERATOR, Mods.id(name), self.codec);
        return dimension;
    }

    /** A layout of the game's own, by name: "archipelago" or "continents". */
    public static Place.Layout layout(String kind, int size) { return Place.ready(kind, size); }

    @Override protected MapCodec<? extends ChunkGenerator> codec() { return codec; }

    private Column column(RandomState random, int min, int height) {
        return new Column(min, height, random.getOrCreateRandomFactory(Mods.id("terrain")).fromHashOf("seed").nextLong());
    }
    private Column run(Column c, int x, int z) {
        c.move(x, z);
        try {
            if (lands != null) blend(c, x, z);
            else shape.shape(c);
        } catch (RuntimeException e) {
            if (!complained) Py.LOG.error("The terrain function failed at x=" + x + " z=" + z + ". The land there is left empty.", e);
            complained = true;
        }
        return c;
    }

    /**
     * The column of the biome here. Its height is the layout's, plus the hills of the biomes around, each counted by how
     * much of the neighbourhood is theirs, so that a border is a slope and not a wall.
     */
    private void blend(Column c, int x, int z) {
        var regions = (Regions) getBiomeSource();
        var plan = regions.plan;
        var here = regions.at(x, z);
        int own = here.biome() % lands.length;
        double[] seen = new double[lands.length];
        double all = 0, base = 0;
        int reach = plan.blend(), step = Math.max(4, reach / 3 & ~3);
        for (int dx = -reach; dx <= reach; dx += step)
            for (int dz = -reach; dz <= reach; dz += step) {
                var spot = regions.at(x + dx, z + dz);
                seen[spot.biome() % lands.length]++;
                base += spot.height();
                all++;
            }
        base /= all;        // without blending: this square's alone
        // hills flatten out under the sea, where the layout has one
        double under = plan.layout() == null ? 1 : Math.max(.2, Math.min(1, (base - (sea - 10)) / 14));
        double sum = 0, count = 0;
        var land = lands[own];
        int built = land.ready() ? 0 : land.build(c);
        boolean empty = !land.ready() && built < c.bottom;
        double mine = land.ready() ? land.relief(c) : built - 66;
        var kept = land.ready() || empty ? null : c.blocks.clone();
        boolean water = sea > c.bottom && (plan.layout() != null || land.ready());
        for (int i = 0; i < lands.length; i++) {
            if (seen[i] == 0) continue;
            double relief = mine;
            if (i != own) {
                if (lands[i].ready()) relief = lands[i].relief(c);
                else {
                    int h = lands[i].build(c);
                    c.move(x, z);
                    if (h < c.bottom) continue;        // a biome without land here has no say
                    relief = h - 66;
                }
            }
            sum += relief * seen[i]; count += seen[i];
            water |= lands[i].ocean() && sea > c.bottom;
        }
        if (kept != null) System.arraycopy(kept, 0, c.blocks, 0, kept.length);
        if (empty) return;
        // an ocean floor is low by itself when no layout says where the sea is
        double sunk = plan.layout() == null ? -22 * oceanShare(seen) / all : 0;
        int surface = (int) Math.round(base + sunk + (count > 0 ? sum / count : mine) * under);
        land.finish(c, surface, built, sea, water, plan.layout() != null);
    }

    private double oceanShare(double[] seen) {
        double n = 0;
        for (int i = 0; i < lands.length; i++) if (lands[i].ocean()) n += seen[i];
        return n;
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
    @Override public int getSeaLevel() { return sea; }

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
            if (!c.blocks[i].getFluidState().isEmpty()) column.setFluid(c.bottom + i, c.blocks[i]);
            else if (!c.blocks[i].isAir()) column.setSolid(c.bottom + i);
        return column;
//#end
    }
}
