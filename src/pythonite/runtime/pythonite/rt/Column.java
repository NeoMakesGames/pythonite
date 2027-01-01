package pythonite.rt;

import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/** One column of a dimension's land, for your own terrain: def land(column). Every block from bottom to top at one x and z. */
public final class Column {
    /** The function that shapes the land. */
    public interface Shape { void shape(Column column); }

    /** East (+) and west (-), in blocks. */
    public int x;
    /** South (+) and north (-), in blocks. */
    public int z;
    /** The lowest height there is. */
    public final int bottom;
    /** The highest height there is. */
    public final int top;

    final BlockState[] blocks;
    private final long seed;
    private long random;

    Column(int bottom, int height, long seed) {
        this.bottom = bottom; this.top = bottom + height - 1; this.seed = seed; blocks = new BlockState[height];
    }
    Column move(int x, int z) {
        this.x = x; this.z = z; random = mix(seed ^ (x * 0x9E3779B97F4A7C15L) ^ (z * 0xC2B2AE3D27D4EB4FL));
        java.util.Arrays.fill(blocks, Blocks.AIR.defaultBlockState());
        return this;
    }

    /** Puts a block at a height. Heights below bottom or above top are ignored. */
    public void set(int y, BlockState block) { if (y >= bottom && y <= top) blocks[y - bottom] = block; }
    /** Puts a block at every height from one to the other, both included. */
    public void fill(int low, int high, BlockState block) { for (int y = Math.max(low, bottom); y <= Math.min(high, top); y++) blocks[y - bottom] = block; }
    /** The block that is at a height now. */
    public BlockState get(int y) { return y >= bottom && y <= top ? blocks[y - bottom] : Blocks.AIR.defaultBlockState(); }
    /** A number from -1 to 1 that changes smoothly from column to column, for hills. Mostly it is near 0. */
    public double noise(@Opt("64.0") double scale, @Opt("3") int octaves, @Opt("0") int layer) {
        return noise(x, z, seed, scale, octaves, layer);
    }
    static double noise(int x, int z, long seed, double scale, int octaves, int layer) {
        double sum = 0, size = 1, all = 0;
        for (int i = 0; i < Math.max(1, octaves); i++, size /= 2) {
            sum += perlin(x / (scale * size), 0.5, z / (scale * size), seed + layer * 31L + i) * size;
            all += size;
        }
        return Math.max(-1, Math.min(1, sum / all * 1.4));
    }
    /** Like noise, but it changes with the height too, for caves and floating land. */
    public double noise_at(int y, @Opt("32.0") double scale, @Opt("0") int layer) {
        return Math.max(-1, Math.min(1, perlin(x / scale, y / scale, z / scale, seed + layer * 31L + 17) * 1.4));
    }
    /** A number from 0 to 1, new each time you ask, but the same again when this column is made again. */
    public double random() {
        random += 0x9E3779B97F4A7C15L;
        return (mix(random) >>> 11) * 0x1.0p-53;
    }

    /** One layer of noise from -1 to 1. */
    static double smooth(double x, double z, long seed) { return perlin(x, 0.5, z, seed); }

    static long mix(long v) {
        v = (v ^ (v >>> 30)) * 0xBF58476D1CE4E5B9L;
        v = (v ^ (v >>> 27)) * 0x94D049BB133111EBL;
        return v ^ (v >>> 31);
    }
    // Ken Perlin's noise, with the corners' directions picked by a hash of the seed.
    private static double perlin(double x, double y, double z, long seed) {
        long X = (long) Math.floor(x), Y = (long) Math.floor(y), Z = (long) Math.floor(z);
        x -= X; y -= Y; z -= Z;
        double u = fade(x), v = fade(y), w = fade(z);
        return lerp(w, lerp(v, lerp(u, corner(seed, X, Y, Z, x, y, z), corner(seed, X + 1, Y, Z, x - 1, y, z)),
                               lerp(u, corner(seed, X, Y + 1, Z, x, y - 1, z), corner(seed, X + 1, Y + 1, Z, x - 1, y - 1, z))),
                       lerp(v, lerp(u, corner(seed, X, Y, Z + 1, x, y, z - 1), corner(seed, X + 1, Y, Z + 1, x - 1, y, z - 1)),
                               lerp(u, corner(seed, X, Y + 1, Z + 1, x, y - 1, z - 1), corner(seed, X + 1, Y + 1, Z + 1, x - 1, y - 1, z - 1))));
    }
    private static double fade(double t) { return t * t * t * (t * (t * 6 - 15) + 10); }
    private static double lerp(double t, double a, double b) { return a + t * (b - a); }
    private static double corner(long seed, long X, long Y, long Z, double x, double y, double z) {
        int h = (int) mix(seed ^ mix(X * 0x9E3779B97F4A7C15L ^ mix(Y * 0xC2B2AE3D27D4EB4FL ^ Z))) & 15;
        double u = h < 8 ? x : y, v = h < 4 ? y : h == 12 || h == 14 ? x : z;
        return ((h & 1) == 0 ? u : -u) + ((h & 2) == 0 ? v : -v);
    }
}
