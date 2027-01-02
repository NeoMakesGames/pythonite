package pythonite.rt;

import net.minecraft.core.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.*;
import net.minecraft.server.level.*;
import net.minecraft.sounds.*;
import net.minecraft.tags.FluidTags;
import net.minecraft.tags.TagKey;
import net.minecraft.world.damagesource.DamageType;
import net.minecraft.world.entity.*;
import net.minecraft.world.item.*;
import net.minecraft.world.level.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.*;
import net.minecraft.world.level.material.*;
import net.minecraft.world.level.redstone.Orientation;

/** The block behind mod.liquid(...). Its handler runs on the server only. */
public class EasyLiquid extends LiquidBlock {
    public interface Touch { void call(Entity entity, ServerLevel world, BlockPos pos, BlockState state); }

    /** Runs every tick for everything that is in the liquid. */
    public Touch on_touch;
    /** The bucket that holds it. */
    public Item bucket;
    /** The fluid tag with its own name, such as "mymod:acid". */
    public TagKey<Fluid> tag;

    private final Kind kind;

    /** What one liquid is like. */
    private record Kind(boolean lava, int spread, int delay, double damage, double fire, boolean infinite, ResourceKey<DamageType> hurt, String coolsInto) {}

    private EasyLiquid(FlowingFluid fluid, BlockBehaviour.Properties p, Kind kind) {
        super(fluid, p);
        this.kind = kind;
    }

    /** The liquid as a fluid: the one that stands still. */
    public FlowingFluid still() { return fluid; }

    public static EasyLiquid add(String name, String tab, boolean lava, int spread, double flowTime, double damage, double fire,
                                 int light, boolean infinite, String coolsInto) {
        var kind = new Kind(lava, spread, Math.max(1, (int) Math.round(flowTime * 20)), damage, fire, infinite,
            ResourceKey.create(Registries.DAMAGE_TYPE, Mods.id(name)), coolsInto);
        var tag = Mods.tag(Registries.FLUID, name);
        var block = ResourceKey.create(Registries.BLOCK, Mods.id(name));
        var props = BlockBehaviour.Properties.of().setId(block).replaceable().noCollision().strength(100f)
            .noLootTable().liquid().lightLevel(s -> light)
//#if < 26.3
            .pushReaction(PushReaction.DESTROY);
//#else
            .pushReaction(PushReaction.POPPED);
//#end
//#if < 26.4
        var still = new Still(kind);
        var flowing = new Flowing(kind);
        still.still = flowing.still = still;
        still.flowing = flowing.flowing = flowing;
        Registry.register(BuiltInRegistries.FLUID, Mods.id(name), still);
        Registry.register(BuiltInRegistries.FLUID, Mods.id("flowing_" + name), flowing);
//#else
        var properties = Fluid.Properties.of().bucketItem(ResourceKey.create(Registries.ITEM, Mods.id(name + "_bucket")))
            .soundEvent(lava ? SoundEvents.BUCKET_FILL_LAVA : SoundEvents.BUCKET_FILL).explosionResistance(100f)
            .drag(lava ? 0.5f : 0.8f).fallDistanceMultiplier(lava ? 0.5f : 0f);
        var still = new Liquid(properties, kind);
        Registry.register(BuiltInRegistries.FLUID, Mods.id(name), still);
//#end
        var b = new EasyLiquid(still, props, kind);
        still.block = b;
//#if < 26.4
        flowing.block = b;
//#end
        Registry.register(BuiltInRegistries.BLOCK, block, b);
        b.tag = tag;
        b.bucket = Mods.item(name + "_bucket", tab, p -> p.craftRemainder(Items.BUCKET).stacksTo(1), p -> new BucketItem(still, p));
//#if < 26.4
        still.bucket = flowing.bucket = b.bucket;
        behave(tag, lava);
//#end
        return b;
    }

    // ---- what happens in it -------------------------------------------
    private static void touch(Kind kind, EasyLiquid block, Level level, BlockPos pos, Entity e) {
        if (!(level instanceof ServerLevel server)) return;
        if (kind.fire > 0) e.igniteForSeconds((float) kind.fire);
        else if (!kind.lava) e.clearFire();
        if (kind.damage > 0 && e instanceof LivingEntity alive)
            alive.hurtServer(server, server.damageSources().source(kind.hurt), (float) kind.damage);
        if (block.on_touch != null) block.on_touch.call(e, server, pos, server.getBlockState(pos));
    }

    // ---- hardening ----------------------------------------------------
    private boolean harden(Level level, BlockPos pos, BlockState state) {
        if (kind.coolsInto == null || !state.getFluidState().isSource()) return false;
        for (var side : Direction.values()) {
            if (side == Direction.DOWN || !level.getFluidState(pos.relative(side)).is(FluidTags.WATER)) continue;
            level.setBlockAndUpdate(pos, BuiltInRegistries.BLOCK.getValue(Identifier.parse(kind.coolsInto)).defaultBlockState());
            level.levelEvent(1501, pos, 0);        // the hiss of lava meeting water
            return true;
        }
        return false;
    }
    @Override protected void onPlace(BlockState state, Level level, BlockPos pos, BlockState old, boolean moved) {
        if (!harden(level, pos, state)) super.onPlace(state, level, pos, old, moved);
    }
    @Override protected void neighborChanged(BlockState state, Level level, BlockPos pos, Block from, Orientation o, boolean moved) {
        if (!harden(level, pos, state)) super.neighborChanged(state, level, pos, from, o, moved);
    }

//#if < 26.4
    // ---- the fluid, up to Minecraft 26.3: two of them, one still and one flowing
    private static void behave(TagKey<Fluid> tag, boolean lava) {
//#if >= 26.1.2
        var how = net.fabricmc.fabric.api.registry.fluid.FluidBehavior.simple().movementSpeed(0.02f).movementSlowdown(lava ? 0.5f : 0.8f)
            .allowMovingDown(true).allowSwimming(!lava).allowSprinting(!lava).allowBoats(!lava).enableDrowning(!lava);
        net.fabricmc.fabric.api.registry.fluid.EntityFluidInteractionRegistry.register(tag, how.build());
//#else
        throw new IllegalStateException("liquids need Minecraft 26.1.2 or newer");
//#end
    }

    private abstract static class Liquid extends FlowingFluid {
        final Kind kind;
        Fluid still, flowing;
        EasyLiquid block;
        Item bucket;

        Liquid(Kind kind) { this.kind = kind; }

        @Override public Fluid getSource() { return still; }
        @Override public Fluid getFlowing() { return flowing; }
        @Override public Item getBucket() { return bucket; }
        @Override public boolean isSame(Fluid f) { return f == still || f == flowing; }
        @Override protected boolean canConvertToSource(ServerLevel level) { return kind.infinite; }
        @Override protected int getSlopeFindDistance(LevelReader level) { return kind.lava ? 2 : 4; }
        @Override protected int getDropOff(LevelReader level) { return 1; }
        @Override public int getTickDelay(LevelReader level) { return kind.delay; }
        @Override protected float getExplosionResistance() { return 100f; }
        @Override public java.util.Optional<SoundEvent> getPickupSound() { return java.util.Optional.of(kind.lava ? SoundEvents.BUCKET_FILL_LAVA : SoundEvents.BUCKET_FILL); }
        @Override protected FluidState getNewLiquid(ServerLevel level, BlockPos pos, BlockState state) {
            var next = super.getNewLiquid(level, pos, state);
            return !next.isEmpty() && next.getAmount() < 8 - kind.spread ? Fluids.EMPTY.defaultFluidState() : next;
        }
        @Override protected BlockState createLegacyBlock(FluidState state) { return block.defaultBlockState().setValue(LiquidBlock.LEVEL, getLegacyLevel(state)); }
        @Override protected boolean canBeReplacedWith(FluidState state, BlockGetter level, BlockPos pos, Fluid other, Direction side) { return side == Direction.DOWN && !isSame(other); }
        @Override protected void beforeDestroyingBlock(LevelAccessor level, BlockPos pos, BlockState state) {
            if (kind.lava) level.levelEvent(1501, pos, 0);
            else Block.dropResources(state, level, pos, state.hasBlockEntity() ? level.getBlockEntity(pos) : null);
        }
        @Override protected void entityInside(Level level, BlockPos pos, Entity e, InsideBlockEffectApplier a) { touch(kind, block, level, pos, e); }
    }
    private static final class Still extends Liquid {
        Still(Kind kind) { super(kind); }
        @Override public boolean isSource(FluidState state) { return true; }
        @Override public int getAmount(FluidState state) { return 8; }
    }
    private static final class Flowing extends Liquid {
        Flowing(Kind kind) { super(kind); }
        @Override protected void createFluidStateDefinition(net.minecraft.world.level.block.state.StateDefinition.Builder<Fluid, FluidState> b) {
            super.createFluidStateDefinition(b);
            b.add(LEVEL);
        }
        @Override public boolean isSource(FluidState state) { return false; }
        @Override public int getAmount(FluidState state) { return state.getValue(LEVEL); }
    }
//#else
    // ---- the fluid, from Minecraft 26.4: one that knows if it is still
    private static final class Liquid extends FlowingFluid {
        final Kind kind;
        EasyLiquid block;

        Liquid(Fluid.Properties p, Kind kind) { super(p); this.kind = kind; }

        @Override protected boolean canConvertToSource(ServerLevel level) { return kind.infinite; }
        @Override protected int getSlopeFindDistance(LevelReader level) { return kind.lava ? 2 : 4; }
        @Override protected int getDropOff(LevelReader level) { return 1; }
        @Override public int getTickDelay(LevelReader level) { return kind.delay; }
        @Override protected FluidState getNewLiquid(ServerLevel level, BlockPos pos, BlockState state) {
            var next = super.getNewLiquid(level, pos, state);
            return !next.isEmpty() && next.getAmount() < 8 - kind.spread ? Fluids.EMPTY.defaultFluidState() : next;
        }
        @Override protected BlockState createLegacyBlock(FluidState state) { return block.defaultBlockState().setValue(LiquidBlock.LEVEL, getLegacyLevel(state)); }
        @Override protected boolean canBeReplacedWith(FluidState state, BlockGetter level, BlockPos pos, FluidState other, Direction side) { return side == Direction.DOWN && other.getType() != this; }
        @Override protected void beforeDestroyingBlock(LevelAccessor level, BlockPos pos, BlockState state) {
            if (kind.lava) level.levelEvent(1501, pos, 0);
            else Block.dropResources(state, level, pos, state.hasBlockEntity() ? level.getBlockEntity(pos) : null);
        }
        @Override protected void entityInside(Level level, BlockPos pos, Entity e, InsideBlockEffectApplier a) { touch(kind, block, level, pos, e); }

        @Override public boolean handleEntityTravelInFluid(LivingEntity e, net.minecraft.world.phys.Vec3 input, double gravity, boolean falling, double y) {
            if (kind.lava) net.fabricmc.fabric.api.block.v1.fluid.FabricFluid.travelLikeInLava(e, this, input, gravity, falling, y);
            else net.fabricmc.fabric.api.block.v1.fluid.FabricFluid.travelLikeInWater(e, this, input, gravity, falling, y);
            return true;
        }
        @Override public boolean canEntityMoveDown(Entity e) { return true; }
        @Override public boolean canEntityDrownInFluid(LivingEntity e) { return !kind.lava; }
        @Override public boolean canSupportBoats(Entity e) { return !kind.lava; }
        @Override public boolean canEntitySprintInFluid(LivingEntity e) { return !kind.lava; }
    }
//#end
}
