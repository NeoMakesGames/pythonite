package pythonite.rt;

import java.util.*;
import net.fabricmc.fabric.api.event.player.UseBlockCallback;
import net.minecraft.core.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.*;
import net.minecraft.server.level.*;
import net.minecraft.sounds.*;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.state.*;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.redstone.Orientation;
import net.minecraft.world.level.portal.TeleportTransition;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.*;

/** mod.portal(...): a frame that a player builds, lights, and walks into. */
public final class Portals extends Block implements Portal {
    /** x: the frame stands along east-west. z: along north-south. y: it lies flat. */
    private static final net.minecraft.world.level.block.state.properties.EnumProperty<Direction.Axis> AXIS = BlockStateProperties.AXIS;
    private static final List<Portals> ALL = new ArrayList<>();

    private ResourceKey<Level> target;
    private String light;
    /** The frame as rows of text, top row first: "." is the portal, " " is anything, other letters are blocks. Empty: any rectangle. */
    private String[] shape;
    private Map<Character, String> letters;
    private boolean flat;

    private Portals(BlockBehaviour.Properties p) {
        super(p);
        registerDefaultState(stateDefinition.any().setValue(AXIS, Direction.Axis.X));
    }

    /** keys and blocks belong together: 'F' and "minecraft:obsidian". */
    public static void add(String name, String target, String light, boolean flat, String[] shape, String keys, String... blocks) {
        var key = ResourceKey.create(Registries.BLOCK, Mods.id(name));
        var block = new Portals(BlockBehaviour.Properties.of().setId(key).noCollision().strength(-1).noLootTable().lightLevel(s -> 11));
        block.target = ResourceKey.create(Registries.DIMENSION, Identifier.parse(target));
        block.light = light; block.flat = flat; block.shape = shape; block.letters = new HashMap<>();
        for (int i = 0; i < keys.length(); i++) block.letters.put(keys.charAt(i), blocks[i]);
        Registry.register(BuiltInRegistries.BLOCK, key, block);
        if (ALL.isEmpty()) UseBlockCallback.EVENT.register(Portals::use);
        ALL.add(block);
    }

    // ---- lighting it --------------------------------------------------
    private static InteractionResult use(Player player, Level level, net.minecraft.world.InteractionHand hand, net.minecraft.world.phys.BlockHitResult hit) {
        ItemStack held = player.getItemInHand(hand);
        if (held.isEmpty() || player.isSpectator()) return InteractionResult.PASS;
        String item = BuiltInRegistries.ITEM.getKey(held.getItem()).toString();
        for (var portal : ALL) {
            if (!portal.light.equals(item) || !portal.isFrame(level.getBlockState(hit.getBlockPos()))) continue;
            var found = portal.find(level, hit.getBlockPos(), hit.getBlockPos().relative(hit.getDirection()));
            if (found == null) continue;
            if (level instanceof ServerLevel server) {
                portal.fill(server, found.inside, found.axis);
                server.playSound(null, hit.getBlockPos(), SoundEvents.PORTAL_TRIGGER, SoundSource.BLOCKS, 0.4f, 1.2f);
                if (held.isDamageableItem()) held.hurtAndBreak(1, player, hand);
            }
            return InteractionResult.SUCCESS;
        }
        return InteractionResult.PASS;
    }
    private void fill(ServerLevel level, List<BlockPos> inside, Direction.Axis axis) {
        for (var p : inside) level.setBlock(p, defaultBlockState().setValue(AXIS, axis), 2 | 16);
    }

    private Block block(char letter) { return BuiltInRegistries.BLOCK.getValue(Identifier.parse(letters.get(letter))); }
    private boolean isFrame(BlockState s) {
        for (var c : letters.keySet()) if (s.is(block(c))) return true;
        return false;
    }
    private static boolean open(BlockState s) { return s.isAir() || s.is(Blocks.FIRE) || s.is(Blocks.SOUL_FIRE); }

    private record Found(List<BlockPos> inside, Direction.Axis axis) {}
    /** The finished frame that this frame block belongs to, if there is one. */
    private Found find(Level level, BlockPos clicked, BlockPos beside) {
        if (shape.length == 0) {
            // the side that was clicked first, then any other, so clicking the front of the frame works too
            var places = new ArrayList<BlockPos>();
            places.add(beside);
            for (var d : Direction.values()) places.add(clicked.relative(d));
            for (var at : places)
                for (var axis : new Direction.Axis[] { Direction.Axis.X, Direction.Axis.Z }) {
                    var inside = rectangle(level, at, axis);
                    if (inside != null) return new Found(inside, axis);
                }
            return null;
        }
        // every way the shape can lie, with every one of its frame blocks at the clicked place
        for (var right : Direction.Plane.HORIZONTAL) {
            var down = flat ? right.getClockWise() : Direction.DOWN;
            for (int row = 0; row < shape.length; row++)
                for (int col = 0; col < shape[row].length(); col++) {
                    char c = shape[row].charAt(col);
                    if (c == '.' || c == ' ' || !level.getBlockState(clicked).is(block(c))) continue;
                    var inside = matches(level, clicked.relative(right, -col).relative(down, -row), right, down);
                    if (inside != null) return new Found(inside, flat ? Direction.Axis.Y : right.getAxis());
                }
        }
        return null;
    }
    private List<BlockPos> matches(Level level, BlockPos corner, Direction right, Direction down) {
        var inside = new ArrayList<BlockPos>();
        for (int row = 0; row < shape.length; row++)
            for (int col = 0; col < shape[row].length(); col++) {
                char c = shape[row].charAt(col);
                if (c == ' ') continue;
                var p = corner.relative(right, col).relative(down, row);
                var s = level.getBlockState(p);
                if (c == '.') {
                    if (!open(s)) return null;
                    inside.add(p);
                } else if (!s.is(block(c))) return null;
            }
        return inside;
    }
    /** Like the nether's: an upright rectangle of any size from 2 x 3 inside, without the corners. */
    private List<BlockPos> rectangle(Level level, BlockPos at, Direction.Axis axis) {
        var east = axis == Direction.Axis.X ? Direction.EAST : Direction.SOUTH;
        if (!open(level.getBlockState(at))) return null;
        var p = at;
        for (int i = 0; i < 21 && open(level.getBlockState(p.below())); i++) p = p.below();
        for (int i = 0; i < 21 && open(level.getBlockState(p.relative(east, -1))); i++) p = p.relative(east, -1);
        int width = 0, height = 0;
        while (width <= 21 && open(level.getBlockState(p.relative(east, width)))) width++;
        while (height <= 21 && open(level.getBlockState(p.above(height)))) height++;
        if (width < 2 || width > 21 || height < 3 || height > 21) return null;
        var inside = new ArrayList<BlockPos>();
        for (int x = 0; x < width; x++) {
            if (!isFrame(level.getBlockState(p.relative(east, x).below())) || !isFrame(level.getBlockState(p.relative(east, x).above(height)))) return null;
            for (int y = 0; y < height; y++) {
                var q = p.relative(east, x).above(y);
                if (!open(level.getBlockState(q))) return null;
                inside.add(q);
            }
        }
        for (int y = 0; y < height; y++)
            if (!isFrame(level.getBlockState(p.relative(east, -1).above(y))) || !isFrame(level.getBlockState(p.relative(east, width).above(y)))) return null;
        return inside;
    }

    // ---- as a block ---------------------------------------------------
    @Override protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> b) { b.add(AXIS); }
    @Override protected VoxelShape getShape(BlockState s, BlockGetter l, BlockPos p, CollisionContext c) {
        return switch (s.getValue(AXIS)) { case X -> Block.box(0, 0, 6, 16, 16, 10); case Z -> Block.box(6, 0, 0, 10, 16, 16); case Y -> Block.box(0, 6, 0, 16, 10, 16); };
    }
    @Override protected VoxelShape getEntityInsideCollisionShape(BlockState s, BlockGetter l, BlockPos p, Entity e) { return getShape(s, l, p, CollisionContext.empty()); }
    /** A broken frame takes the portal with it. */
    @Override protected void neighborChanged(BlockState st, Level level, BlockPos pos, Block from, Orientation o, boolean moved) {
        var axis = st.getValue(AXIS);
        for (var d : Direction.values()) {
            if (d.getAxis() == (axis == Direction.Axis.X ? Direction.Axis.Z : axis == Direction.Axis.Z ? Direction.Axis.X : Direction.Axis.Y)) continue;
            var next = level.getBlockState(pos.relative(d));
            if (!next.is(this) && !isFrame(next)) { level.setBlockAndUpdate(pos, Blocks.AIR.defaultBlockState()); return; }
        }
    }

    // ---- walking into it ----------------------------------------------
    @Override protected void entityInside(BlockState s, Level level, BlockPos pos, Entity e, InsideBlockEffectApplier effects, boolean b) {
        if (e.canUsePortal(false)) e.setAsInsidePortal(this, pos);
    }
    @Override public int getPortalTransitionTime(ServerLevel level, Entity e) {
        return e instanceof Player p ? (p.getAbilities().invulnerable ? 1 : 60) : 0;
    }
    /** From anywhere to the portal's dimension, and from there back to the overworld. */
    @Override public TeleportTransition getPortalDestination(ServerLevel from, Entity e, BlockPos pos) {
        var to = from.getServer().getLevel(from.dimension() == target ? Level.OVERWORLD : target);
        if (to == null) return null;
        double scale = from.dimensionType().coordinateScale() / to.dimensionType().coordinateScale();
        var near = to.getWorldBorder().clampToBounds(pos.getX() * scale, pos.getY(), pos.getZ() * scale);
        var there = existing(to, near);
        if (there == null) there = build(to, near);
        var axis = to.getBlockState(there).getValue(AXIS);
        var at = Vec3.atBottomCenterOf(there);
        if (axis == Direction.Axis.Y) at = at.add(0, 0.7, 0);
        return new TeleportTransition(to, at, Vec3.ZERO, e.getYRot(), e.getXRot(), TeleportTransition.PLAY_PORTAL_SOUND.then(TeleportTransition.PLACE_PORTAL_TICKET));
    }
    /** The lowest block of the nearest lit portal of this kind, up to 16 blocks to each side. */
    private BlockPos existing(ServerLevel level, BlockPos near) {
        BlockPos best = null;
        var p = new BlockPos.MutableBlockPos();
        for (int x = near.getX() - 16; x <= near.getX() + 16; x++)
            for (int z = near.getZ() - 16; z <= near.getZ() + 16; z++) {
                var chunk = level.getChunk(x >> 4, z >> 4);
                for (int y = level.getMinY(); y <= level.getMaxY(); y++)
                    if (chunk.getBlockState(p.set(x, y, z)).is(this)) {
                        if (best == null || p.distSqr(near) < best.distSqr(near)) best = p.immutable();
                        break;
                    }
            }
        return best;
    }
    /** A new frame, already lit, on the ground. Returns a place in the portal. */
    private BlockPos build(ServerLevel level, BlockPos near) {
        var ground = Easy.ground(level, near.getX(), near.getZ());
        var rows = shape.length > 0 ? shape : new String[] { "####", "#..#", "#..#", "#..#", "####" };
        var frame = shape.length > 0 ? null : block(letters.keySet().iterator().next());
        int width = 0, low = 0, place = 0;
        for (var row : rows) width = Math.max(width, row.length());
        for (int row = 0; row < rows.length; row++)
            if (rows[row].indexOf('.') >= 0) { low = row; place = rows[row].indexOf('.'); }    // the lowest row with portal in it
        var right = Direction.EAST;
        var down = flat ? Direction.SOUTH : Direction.DOWN;
        // upright: the lowest portal row is at the feet. flat: the shape is level with the ground.
        var corner = flat ? ground.below().relative(right, -place).relative(down, -low) : ground.relative(right, -place).above(low);
        var inside = new ArrayList<BlockPos>();
        for (int row = 0; row < rows.length; row++)
            for (int col = 0; col < width; col++) {
                var p = corner.relative(right, col).relative(down, row);
                char c = col < rows[row].length() ? rows[row].charAt(col) : ' ';
                if (!flat)      // room to step out, and something to stand on
                    for (int side : new int[] { -1, 1 }) {
                        var beside = p.relative(Direction.SOUTH, side);
                        if (p.getY() >= ground.getY()) level.setBlockAndUpdate(beside, Blocks.AIR.defaultBlockState());
                        else if (level.getBlockState(beside).isAir()) level.setBlockAndUpdate(beside, level.getBlockState(p).isAir() ? (frame != null ? frame : Blocks.STONE).defaultBlockState() : level.getBlockState(p));
                    }
                if (c == '.') { inside.add(p); level.setBlock(p, Blocks.AIR.defaultBlockState(), 2 | 16); }
                else if (c != ' ') level.setBlock(p, (frame != null ? frame : block(c)).defaultBlockState(), 2 | 16);
            }
        fill(level, inside, flat ? Direction.Axis.Y : right.getAxis());
        return corner.relative(right, place).relative(down, low);
    }
}
