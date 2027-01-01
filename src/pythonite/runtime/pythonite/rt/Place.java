package pythonite.rt;

import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.biome.Biome;

/** One place of a dimension's layout: def layout(place). It decides how high the land is in general, and which biome. */
public final class Place {
    /** The function that lays a dimension out. */
    public interface Layout { void lay(Place place); }

    /** East (+) and west (-), in blocks. */
    public final int x;
    /** South (+) and north (-), in blocks. */
    public final int z;
    /** How high the ground is here in general; each biome puts its hills on top. Below the sea level it is sea. */
    public double height = 66;
    /** The biome here, or null to let the game spread them. */
    public ResourceKey<Biome> biome;

    private final long seed;
    private long random;

    Place(int x, int z, long seed) {
        this.x = x; this.z = z; this.seed = seed;
        random = Column.mix(seed ^ (x * 0x9E3779B97F4A7C15L) ^ (z * 0xC2B2AE3D27D4EB4FL));
    }

    /** A number from -1 to 1 that changes smoothly from place to place. A bigger scale makes wider shapes. */
    public double noise(@Opt("256.0") double scale, @Opt("3") int octaves, @Opt("0") int layer) {
        return Column.noise(x, z, seed, scale, octaves, layer);
    }
    /** How many blocks to the nearest of the points scattered about `spacing` blocks apart: the middles of islands, say. */
    public double nearest(double spacing, @Opt("0") int layer) {
        long s = Column.mix(seed + layer * 31L + 7);
        long cx = (long) Math.floor(x / spacing), cz = (long) Math.floor(z / spacing);
        double best = Double.MAX_VALUE;
        for (long i = cx - 1; i <= cx + 1; i++)
            for (long j = cz - 1; j <= cz + 1; j++) {
                long h = Column.mix(s ^ Column.mix(i * 0x9E3779B97F4A7C15L ^ Column.mix(j)));
                double dx = (i + .15 + .7 * ((h >>> 8 & 1023) / 1024.0)) * spacing - x, dz = (j + .15 + .7 * ((h >>> 24 & 1023) / 1024.0)) * spacing - z;
                best = Math.min(best, dx * dx + dz * dz);
            }
        return Math.sqrt(best);
    }
    /** A number from 0 to 1, new each time you ask, but the same again when this place is made again. */
    public double random() {
        random += 0x9E3779B97F4A7C15L;
        return (Column.mix(random) >>> 11) * 0x1.0p-53;
    }

    /** The ready-made layouts. size: how wide an island or a continent is, in blocks. */
    static Layout ready(String kind, int size) {
        if (kind.equals("continents"))
            return p -> {
                double land = p.noise(size * 2.5, 4, 201) * 5 + .3;
                p.height = 66 + Math.max(-1, Math.min(0, land - .5)) * 24 + Math.max(0, Math.min(1, land)) * 2;
            };
        return p -> {       // archipelago: islands of different sizes with ragged coasts
            double spacing = size * 1.6;
            double d = p.nearest(spacing, 202) + p.noise(size * .45, 3, 203) * size * .28;
            double r = size * .5 * (1 + p.noise(spacing * 1.7, 1, 204) * .5);
            double land = Math.max(0, Math.min(1, (r - d) / (size * .22) + .5));
            p.height = 42 + land * land * (3 - 2 * land) * 26 + p.noise(70, 2, 205) * 3;
        };
    }
}
