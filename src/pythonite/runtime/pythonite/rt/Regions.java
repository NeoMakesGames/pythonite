package pythonite.rt;

import com.mojang.serialization.MapCodec;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.minecraft.core.Holder;
import net.minecraft.world.level.biome.*;

/** The layout of a dimension whose biomes shape their own land: which biome is where, and how high the ground is. */
public final class Regions extends BiomeSource {
    private static volatile long seed;
    static { ServerLifecycleEvents.SERVER_STARTING.register(server -> seed = server.getWorldGenSettings().options().seed()); }

    static void listen() { }       // loads this class, so that the world's seed is heard of

    /** What mod.dimension(...) said about the layout. */
    public record Plan(int size, int blend, int sea, Place.Layout layout) {}
    /** What the layout says about one square of 4 x 4 blocks. */
    record Spot(int biome, float height) {}

    final List<Holder<Biome>> biomes;
    final Plan plan;
    private final Land[] lands;
    private final int[] wet, dry;          // the numbers of the sea biomes and of the others
    private final Map<Long, Spot> known = new ConcurrentHashMap<>();
    private volatile long knownFor;
    private boolean complained;

    Regions(List<Holder<Biome>> biomes, Plan plan, Land[] lands) {
        this.biomes = biomes; this.plan = plan; this.lands = lands;
        var w = new ArrayList<Integer>();
        var d = new ArrayList<Integer>();
        for (int i = 0; i < lands.length; i++) (plan.layout() != null && lands[i].ocean() ? w : d).add(i);
        if (d.isEmpty()) d.addAll(w);
        wet = w.stream().mapToInt(i -> i).toArray();
        dry = d.stream().mapToInt(i -> i).toArray();
    }

    /** The layout at these blocks. The same for a square of 4 x 4, as the game keeps its biomes. */
    Spot at(int x, int z) {
        x &= ~3; z &= ~3;
        if (knownFor != seed || known.size() > 200_000) { known.clear(); knownFor = seed; }
        long key = ((long) x << 32) ^ (z & 0xffffffffL);
        var spot = known.get(key);
        if (spot == null) known.put(key, spot = work(x, z));
        return spot;
    }

    private Spot work(int x, int z) {
        var place = new Place(x + 2, z + 2, seed);
        if (plan.layout() != null)
            try {
                plan.layout().lay(place);
            } catch (RuntimeException e) {
                if (!complained) Py.LOG.error("The layout function failed at x=" + x + " z=" + z + ".", e);
                complained = true;
            }
        if (place.biome != null)
            for (int i = 0; i < lands.length; i++)
                if (lands[i].is(place.biome)) return new Spot(i, (float) place.height);
        int[] from = wet.length > 0 && place.height < plan.sea() - 2 ? wet : dry;
        return new Spot(from[spread(x, z, from.length)], (float) place.height);
    }

    /** Patches about `size` blocks across, with wavy edges: one of n for each. */
    private int spread(int x, int z, int n) {
        if (n == 1) return 0;
        long s = seed;
        double size = plan.size();
        double wx = x + Column.smooth(x / (size * .4), z / (size * .4), s + 1) * size * .3;
        double wz = z + Column.smooth(x / (size * .4), z / (size * .4), s + 2) * size * .3;
        long cx = (long) Math.floor(wx / size), cz = (long) Math.floor(wz / size);
        double best = Double.MAX_VALUE;
        long pick = 0;
        for (long i = cx - 1; i <= cx + 1; i++)
            for (long j = cz - 1; j <= cz + 1; j++) {
                long h = Column.mix(s ^ Column.mix(i * 0x9E3779B97F4A7C15L ^ Column.mix(j)));
                double dx = (i + .15 + .7 * ((h >>> 8 & 1023) / 1024.0)) * size - wx, dz = (j + .15 + .7 * ((h >>> 24 & 1023) / 1024.0)) * size - wz;
                if (dx * dx + dz * dz < best) { best = dx * dx + dz * dz; pick = h >>> 40; }
            }
        return (int) (pick % n);
    }

    @Override protected MapCodec<? extends BiomeSource> codec() { return MapCodec.unit(this); }
    @Override protected Stream<Holder<Biome>> collectPossibleBiomes() { return biomes.stream(); }
    private Holder<Biome> biomeAt(int quartX, int quartZ) { return biomes.get(at(quartX << 2, quartZ << 2).biome() % biomes.size()); }
//#if < 26.3
    @Override public Holder<Biome> getNoiseBiome(int x, int y, int z, Climate.Sampler sampler) { return biomeAt(x, z); }
//#end
//#if == 26.3
    @Override public BiomeResolver createResolver(Climate.Sampler sampler) { return (x, y, z) -> biomeAt(x, z); }
//#end
//#if > 26.3
    @Override public NoiseBiomeResolver createResolver(Climate.Sampler sampler) { return (x, y, z) -> biomeAt(x, z); }
//#end
}
