package pythonite.rt;

import net.minecraft.core.*;
import net.minecraft.server.level.*;
import net.minecraft.util.RandomSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.*;
import net.minecraft.world.level.redstone.Orientation;
import net.minecraft.world.phys.BlockHitResult;

/** The block behind mod.block(...). Handlers run on the server only. */
public class EasyBlock extends Block {
    public interface Use { InteractionResult call(ServerPlayer player, ServerLevel world, BlockPos pos, BlockState state, Direction side); }
    public interface Step { void call(Entity entity, ServerLevel world, BlockPos pos, BlockState state); }
    public interface Place { void call(ServerPlayer player, ServerLevel world, BlockPos pos, BlockState state); }
    public interface Break { void call(ServerPlayer player, ServerLevel world, BlockPos pos, BlockState state); }
    public interface Tick { void call(ServerLevel world, BlockPos pos, BlockState state); }
    public interface Shot { void call(Projectile projectile, ServerLevel world, BlockPos pos, BlockState state); }

    public Use on_use; public Step on_step, on_touch; public Place on_place; public Break on_break; public Tick on_random_tick, on_tick, on_neighbor_change; public Shot on_shot;

    public EasyBlock(BlockBehaviour.Properties p) { super(p); }

    @Override protected InteractionResult useWithoutItem(BlockState st, Level l, BlockPos pos, Player p, BlockHitResult h) {
        if (on_use == null) return super.useWithoutItem(st, l, pos, p, h);
        return p instanceof ServerPlayer sp ? on_use.call(sp, (ServerLevel) l, pos, st, h.getDirection()) : InteractionResult.SUCCESS;
    }
    @Override public void stepOn(Level l, BlockPos pos, BlockState st, Entity e) { super.stepOn(l, pos, st, e); if (on_step != null && l instanceof ServerLevel s) on_step.call(e, s, pos, st); }
    @Override protected void entityInside(BlockState st, Level l, BlockPos pos, Entity e, InsideBlockEffectApplier a, boolean b) { super.entityInside(st, l, pos, e, a, b); if (on_touch != null && l instanceof ServerLevel s) on_touch.call(e, s, pos, st); }
    @Override public void setPlacedBy(Level l, BlockPos pos, BlockState st, LivingEntity by, ItemStack i) { super.setPlacedBy(l, pos, st, by, i); if (on_place != null && by instanceof ServerPlayer sp) on_place.call(sp, (ServerLevel) l, pos, st); }
    @Override public BlockState playerWillDestroy(Level l, BlockPos pos, BlockState st, Player p) { if (on_break != null && p instanceof ServerPlayer sp) on_break.call(sp, (ServerLevel) l, pos, st); return super.playerWillDestroy(l, pos, st, p); }
    @Override protected void randomTick(BlockState st, ServerLevel l, BlockPos pos, RandomSource r) { if (on_random_tick != null) on_random_tick.call(l, pos, st); }
    @Override protected void tick(BlockState st, ServerLevel l, BlockPos pos, RandomSource r) { if (on_tick != null) on_tick.call(l, pos, st); }
    @Override protected void neighborChanged(BlockState st, Level l, BlockPos pos, Block b, Orientation o, boolean m) { super.neighborChanged(st, l, pos, b, o, m); if (on_neighbor_change != null && l instanceof ServerLevel s) on_neighbor_change.call(s, pos, st); }
    @Override protected void onProjectileHit(Level l, BlockState st, BlockHitResult h, Projectile p) { super.onProjectileHit(l, st, h, p); if (on_shot != null && l instanceof ServerLevel s) on_shot.call(p, s, h.getBlockPos(), st); }
}
