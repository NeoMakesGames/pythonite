package pythonite.rt;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/** How one biome of a dimension shapes its land: mod.biome(terrain=..., layers=...). */
public final class Land {
    /** A ready-made shape, or null: then the function. */
    private final String kind;
    private final Column.Shape function;
    /** Block and thickness by turns, from the surface down; a thickness of 0 is everything below. Null: as built. */
    private final String[] layers;
    private BlockState[] states;
    private int[] thick;

    /** The id of the biome, as the mod's code knows it. */
    private final String biome;

    public Land(String biome, String kind, String... layers) { this.biome = biome; this.kind = kind; this.function = null; this.layers = layers; }
    public Land(String biome, Column.Shape function, String... layers) { this.biome = biome; this.kind = null; this.function = function; this.layers = layers; }

    boolean is(net.minecraft.resources.ResourceKey<?> key) { return key.identifier().toString().equals(biome); }

    boolean ocean() { return "ocean".equals(kind); }
    boolean ready() { return function == null; }

    /** The height of the ready-made shape at this column. */
    int height(Column c) {
        return (int) Math.round(switch (kind) {
            case "flat" -> 66;
            case "hills" -> 76 + c.noise(90, 3, 101) * 22;
            case "mountains" -> {
                double ridge = 1 - Math.abs(c.noise(170, 4, 102));
                yield 72 + ridge * ridge * ridge * 95 * Math.max(0, .75 + c.noise(420, 2, 103)) + c.noise(40, 2, 104) * 6;
            }
            case "plateau" -> 66 + Math.max(0, Math.min(3, Math.floor((c.noise(120, 2, 105) + .35) * 6))) * 9 + c.noise(30, 2, 106) * 1.5;
            case "dunes" -> 67 + (1 - Math.abs(Math.sin(c.x / 17.0 + c.noise(110, 2, 107) * 5))) * 7 + c.noise(140, 2, 108) * 4;
            case "ocean" -> 44 + c.noise(100, 3, 109) * 10;
            default -> 66 + c.noise(110, 3, 110) * 6;       // plains
        });
    }

    /** Runs the function into the column and says where its surface is (bottom - 1: there is no land). */
    int build(Column c) {
        function.shape(c);
        for (int i = c.blocks.length - 1; i >= 0; i--)
            if (solid(c.blocks[i])) return c.bottom + i;
        return c.bottom - 1;
    }
    static boolean solid(BlockState s) { return !s.isAir() && s.getFluidState().isEmpty(); }

    private void read() {
        if (states != null) return;
        String[] given = layers != null ? layers : "dunes".equals(kind) || ocean() ? new String[] { "minecraft:sand", "4", "minecraft:stone", "0" }
            : new String[] { "minecraft:grass_block", "1", "minecraft:dirt", "3", "minecraft:stone", "0" };
        var s = new BlockState[given.length / 2];
        thick = new int[s.length];
        for (int i = 0; i < s.length; i++) {
            s[i] = BuiltInRegistries.BLOCK.getValue(Identifier.parse(given[i * 2])).defaultBlockState();
            thick[i] = Integer.parseInt(given[i * 2 + 1]);
        }
        states = s;
    }

    /** How far the ground of this biome's ready-made shape is from its usual 66 (44 under the sea). */
    double relief(Column c) { return height(c) - (ocean() ? 44 : 66); }

    /** The finished column, with its surface at the given height. own is what build() said; sea is the water's height. */
    void finish(Column c, int surface, int own, int sea, boolean water, boolean coast) {
        var blocks = c.blocks;
        if (ready()) {
            c.fill(c.bottom, surface, Blocks.STONE.defaultBlockState());
        } else if (own >= c.bottom && surface != own) {        // move the land up or down; water stays where it was
            var old = blocks.clone();
            int by = surface - own;
            for (int i = 0; i < blocks.length; i++) {
                int from = Math.max(0, i - by);
                var s = from < old.length && solid(old[from]) ? old[from] : Blocks.AIR.defaultBlockState();
                blocks[i] = s.isAir() && !old[i].getFluidState().isEmpty() ? old[i] : s;
            }
        }
        if (water && surface < sea)
            for (int y = surface + 1; y <= sea; y++) if (c.get(y).isAir()) c.set(y, Blocks.WATER.defaultBlockState());
        if (ready() || layers != null) paint(c, sea, water);
        if (coast && layers == null && surface >= sea - 6 && surface <= sea + 1 && c.get(surface).is(Blocks.GRASS_BLOCK))
            for (int y = surface; y > surface - 3; y--) c.set(y, Blocks.SAND.defaultBlockState());     // a beach
        if (blocks.length > 0 && solid(blocks[0])) blocks[0] = Blocks.BEDROCK.defaultBlockState();
    }

    private void paint(Column c, int sea, boolean water) {
        read();
        var blocks = c.blocks;
        int depth = 0, layer = 0, used = 0;
        for (int i = blocks.length - 1; i >= 0; i--) {
            if (!solid(blocks[i])) continue;
            var put = states[layer];
            if (depth == 0 && water && put.is(Blocks.GRASS_BLOCK) && c.bottom + i < sea) put = Blocks.DIRT.defaultBlockState();
            blocks[i] = put;
            depth++;
            if (thick[layer] > 0 && ++used >= thick[layer]) {
                used = 0;
                if (++layer == states.length) break;
            }
        }
    }
}
