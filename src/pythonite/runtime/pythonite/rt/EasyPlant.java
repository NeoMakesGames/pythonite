package pythonite.rt;

import net.minecraft.core.*;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.ScheduledTickAccess;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.state.*;
import net.minecraft.world.phys.shapes.*;

/** The block behind mod.plant(...): it stands on some kinds of ground, and breaks when that goes. */
public class EasyPlant extends EasyBlock {
    /** Ids of blocks, or "#" and a tag, that it stands on. Set right after the block is made. */
    public String[] soil = new String[0];

    public EasyPlant(BlockBehaviour.Properties p) { super(p); }

    public static <T extends Block> T on(T block, String... soil) { ((EasyPlant) block).soil = soil; return block; }

    private boolean holds(BlockState ground) {
        for (var s : soil) {
            if (s.startsWith("#") ? ground.is(net.minecraft.tags.TagKey.create(net.minecraft.core.registries.Registries.BLOCK, net.minecraft.resources.Identifier.parse(s.substring(1))))
                    : net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(ground.getBlock()).toString().equals(s)) return true;
        }
        return false;
    }
    @Override protected boolean canSurvive(BlockState state, LevelReader level, BlockPos pos) { return holds(level.getBlockState(pos.below())); }
    @Override protected BlockState updateShape(BlockState state, LevelReader level, ScheduledTickAccess ticks, BlockPos pos, Direction side, BlockPos from, BlockState other, RandomSource random) {
        return side == Direction.DOWN && !holds(other) ? Blocks.AIR.defaultBlockState() : super.updateShape(state, level, ticks, pos, side, from, other, random);
    }
    @Override protected VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) { return Block.box(3, 0, 3, 13, 13, 13); }
}
