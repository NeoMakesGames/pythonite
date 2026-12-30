package pythonite.rt;

import java.util.function.*;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.block.state.*;

/** A block with a block entity: mod.block(..., entity=MyBlockEntity). */
public class EasyEntityBlock extends EasyBlock implements EntityBlock {
    private final BiFunction<BlockPos, BlockState, BlockEntity> make; private final Consumer<BlockEntity> ticker;
    public EasyEntityBlock(BlockBehaviour.Properties p, BiFunction<BlockPos, BlockState, BlockEntity> make, Consumer<BlockEntity> ticker) { super(p); this.make = make; this.ticker = ticker; }
    @Override public BlockEntity newBlockEntity(BlockPos p, BlockState s) { return make.apply(p, s); }
    @Override public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level l, BlockState s, BlockEntityType<T> t) {
        return ticker == null || l.isClientSide() ? null : (w, p, st, e) -> ticker.accept(e);
    }
}
