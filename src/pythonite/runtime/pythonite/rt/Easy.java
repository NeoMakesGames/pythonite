package pythonite.rt;

import java.util.*;
import net.minecraft.core.*;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.sounds.*;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.effect.*;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.item.*;
import net.minecraft.world.item.component.CustomData;
import net.minecraft.world.level.*;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.*;

/**
 * The easy helpers. Every public static method here becomes a method on its first parameter's
 * type: tell(Player, Component) is player.tell("hi"). get_x / set_x become the property x.
 */
public final class Easy {
    private static ServerLevel server(Level l, String what) {
        if (l instanceof ServerLevel s) return s;
        throw new IllegalStateException(what + " only works on the server side");
    }

    // ---- players ------------------------------------------------------
    /** Shows a message in the player's chat. */
    public static void tell(Player p, Component message) { p.sendSystemMessage(message); }
    /** Shows a message above the hotbar. */
    public static void actionbar(Player p, Component message) { p.sendOverlayMessage(message); }
    /** Shows a big title in the middle of the screen. */
    public static void title(Player p, Component title, @Opt("net.minecraft.network.chat.Component.empty()") Component subtitle, @Opt("3.0") double seconds) {
        if (!(p instanceof ServerPlayer s)) return;
        s.connection.send(new ClientboundSetTitlesAnimationPacket(10, (int) (seconds * 20), 10));
        s.connection.send(new ClientboundSetSubtitleTextPacket(subtitle));
        s.connection.send(new ClientboundSetTitleTextPacket(title));
    }
    /** Gives items; what does not fit is dropped at the player's feet. */
    public static void give(Player p, ItemLike item, @Opt("1") int count) {
        int max = new ItemStack(item).getMaxStackSize();
        for (int left = count; left > 0; left -= max) give(p, new ItemStack(item, Math.min(left, max)));
    }
    public static void give(Player p, ItemStack stack) { if (!p.addItem(stack)) p.spawnAtLocation(server(p.level(), "give()"), stack); }
    /** How many of an item the player carries. */
    public static int count_item(Player p, ItemLike item) { int n = 0; var inv = p.getInventory(); for (int i = 0; i < inv.getContainerSize(); i++) if (inv.getItem(i).getItem() == item.asItem()) n += inv.getItem(i).getCount(); return n; }
    public static boolean has(Player p, ItemLike item, @Opt("1") int count) { return count_item(p, item) >= count; }
    /** Takes items away. Returns False, and takes nothing, if the player does not have enough. */
    public static boolean take(Player p, ItemLike item, @Opt("1") int count) {
        if (!has(p, item, count)) return false;
        var inv = p.getInventory();
        for (int i = 0; i < inv.getContainerSize() && count > 0; i++) {
            var s = inv.getItem(i);
            if (s.getItem() == item.asItem()) { int n = Math.min(count, s.getCount()); s.shrink(n); count -= n; }
        }
        return true;
    }
    public static void feed(Player p, int food, @Opt("0.6") double saturation) { p.getFoodData().eat(food, (float) saturation); }
    public static int get_food(Player p) { return p.getFoodData().getFoodLevel(); }
    public static void set_food(Player p, int v) { p.getFoodData().setFoodLevel(v); }
    public static void give_xp(Player p, int points) { p.giveExperiencePoints(points); }
    public static ItemStack get_held_item(Player p) { return p.getMainHandItem(); }
    public static boolean get_sneaking(Entity p) { return p.isShiftKeyDown(); }
    public static boolean get_sprinting(Entity p) { return p.isSprinting(); }
    public static boolean get_creative(Player p) { return p.isCreative(); }
    public static void set_cooldown(Player p, ItemLike item, double seconds) { p.getCooldowns().addCooldown(new ItemStack(item), (int) (seconds * 20)); }
    public static boolean on_cooldown(Player p, ItemLike item) { return p.getCooldowns().isOnCooldown(new ItemStack(item)); }

    // ---- entities -----------------------------------------------------
    public static String get_name(Entity e) { return e.getName().getString(); }
    public static void set_name(Entity e, String name) { e.setCustomName(Conv.text(name)); e.setCustomNameVisible(name != null && !name.isEmpty()); }
    public static Vec3 get_pos(Entity e) { return e.position(); }
    public static void set_pos(Entity e, Vec3 p) { teleport(e, p); }
    public static BlockPos get_block_pos(Entity e) { return e.blockPosition(); }
    public static Level get_world(Entity e) { return e.level(); }
    public static ServerLevel get_world(ServerPlayer e) { return e.level(); }
    public static Vec3 get_look(Entity e) { return e.getLookAngle(); }
    public static Vec3 get_velocity(Entity e) { return e.getDeltaMovement(); }
    public static void set_velocity(Entity e, Vec3 v) {
        e.setDeltaMovement(v); e.needsSync = true;
        if (e instanceof ServerPlayer s) s.connection.send(new ClientboundSetEntityMotionPacket(s));
    }
    /** Pushes an entity; launch(0, 1, 0) throws it up. */
    public static void launch(Entity e, double x, double y, double z) { set_velocity(e, e.getDeltaMovement().add(x, y, z)); }
    public static void teleport(Entity e, Vec3 p) { e.teleportTo(p.x(), p.y(), p.z()); }
    public static void teleport(Entity e, double x, double y, double z) { e.teleportTo(x, y, z); }
    public static void teleport(Entity e, ServerLevel world, Vec3 p) { e.teleportTo(world, p.x(), p.y(), p.z(), Set.of(), e.getYRot(), e.getXRot(), true); }
    public static void set_on_fire(Entity e, double seconds) { e.igniteForSeconds((float) seconds); }
    /** Hurts an entity by an amount (2 is one heart). */
    public static boolean damage(Entity e, double amount, @Opt("null") Entity by) {
        var l = server(e.level(), "damage()"); var s = l.damageSources();
        var src = by instanceof Player p ? s.playerAttack(p) : by instanceof LivingEntity m ? s.mobAttack(m) : s.generic();
        return e.hurtServer(l, src, (float) amount);
    }
    public static void kill(Entity e) { e.kill(server(e.level(), "kill()")); }
    /** Every other entity within a distance. */
    public static List<Entity> nearby(Entity e, double radius) { var l = e.level().getEntities(e, e.getBoundingBox().inflate(radius), x -> x.distanceToSqr(e) <= radius * radius); return new ArrayList<>(l); }
    public static <T extends Entity> List<T> nearby(Entity e, double radius, Class<T> type) { var l = new ArrayList<T>(); for (var x : nearby(e, radius)) if (type.isInstance(x)) l.add(type.cast(x)); return l; }
    /** The block an entity looks at, or None. */
    public static BlockPos looking_at(Entity e, @Opt("5.0") double distance) {
        return e.pick(distance, 1f, false) instanceof BlockHitResult h && h.getType() == HitResult.Type.BLOCK ? h.getBlockPos() : null;
    }
    /** The entity an entity looks at, or None. Blocks in between hide it. */
    public static Entity looking_at_entity(Entity e, @Opt("5.0") double distance) {
        Vec3 from = e.getEyePosition(), dir = e.getViewVector(1f).scale(distance);
        double max = e.pick(distance, 1f, false).getLocation().distanceToSqr(from);
        var h = ProjectileUtil.getEntityHitResult(e, from, from.add(dir), e.getBoundingBox().expandTowards(dir).inflate(1), x -> !x.isSpectator() && x.isPickable(), max);
        return h == null ? null : h.getEntity();
    }
    /** Adds a potion effect. level 1 is the normal strength. */
    public static void add_effect(LivingEntity e, Holder<MobEffect> effect, double seconds, @Opt("1") int level, @Opt("true") boolean particles) {
        e.addEffect(new MobEffectInstance(effect, seconds < 0 ? MobEffectInstance.INFINITE_DURATION : (int) (seconds * 20), level - 1, false, particles));
    }
    public static double get_attribute(LivingEntity e, Holder<Attribute> a) { return e.getAttributeValue(a); }
    public static void set_attribute(LivingEntity e, Holder<Attribute> a, double v) { var i = e.getAttribute(a); if (i == null) throw new IllegalArgumentException("this entity does not have that attribute"); i.setBaseValue(v); }

    // ---- worlds -------------------------------------------------------
    public static Block get_block(BlockGetter w, BlockPos p) { return w.getBlockState(p).getBlock(); }
    public static BlockState get_state(BlockGetter w, BlockPos p) { return w.getBlockState(p); }
    public static boolean set_block(LevelWriter w, BlockPos p, BlockState s) { return w.setBlock(p, s, 3); }
    public static boolean break_block(Level w, BlockPos p, @Opt("true") boolean drop) { return w.destroyBlock(p, drop); }
    public static boolean is_air(BlockGetter w, BlockPos p) { return w.getBlockState(p).isAir(); }
    /** Spawns an entity and returns it. */
    public static <T extends Entity> T spawn(Level w, EntityType<T> type, Vec3 p) {
        var l = server(w, "spawn()");
        T e = type.create(l, EntitySpawnReason.EVENT);
        if (e == null) throw new IllegalStateException("this entity can't be spawned here");
        e.snapTo(p.x(), p.y(), p.z());
        if (e instanceof Mob m) m.finalizeSpawn(l, l.getCurrentDifficultyAt(BlockPos.containing(p)), EntitySpawnReason.EVENT, null);
        l.addFreshEntity(e);
        return e;
    }
    public static void strike_lightning(Level w, Vec3 p, @Opt("false") boolean harmless) {
        var l = server(w, "strike_lightning()");
        var b = EntityTypes.LIGHTNING_BOLT.create(l, EntitySpawnReason.EVENT);
        b.snapTo(p.x(), p.y(), p.z()); b.setVisualOnly(harmless); l.addFreshEntity(b);
    }
    /** Makes an explosion. A creeper's power is 3, TNT's is 4. */
    public static void explosion(Level w, Vec3 p, @Opt("4.0") double power, @Opt("false") boolean fire, @Opt("true") boolean break_blocks) {
        w.explode(null, p.x(), p.y(), p.z(), (float) power, fire, break_blocks ? Level.ExplosionInteraction.TNT : Level.ExplosionInteraction.NONE);
    }
    public static void sound(Level w, SoundEvent s, Vec3 p, @Opt("1.0") double volume, @Opt("1.0") double pitch) { w.playSound(null, p.x(), p.y(), p.z(), s, SoundSource.NEUTRAL, (float) volume, (float) pitch); }
    public static void particles(Level w, ParticleOptions t, Vec3 p, @Opt("10") int count, @Opt("0.5") double spread, @Opt("0.0") double speed) {
        if (w instanceof ServerLevel l) l.sendParticles(t, p.x(), p.y(), p.z(), count, spread, spread, spread, speed);
        else for (int i = 0; i < count; i++) w.addParticle(t, p.x() + (Math.random() - .5) * 2 * spread, p.y() + (Math.random() - .5) * 2 * spread, p.z() + (Math.random() - .5) * 2 * spread, 0, speed, 0);
    }
    public static ItemEntity drop(Level w, ItemLike item, Vec3 p, @Opt("1") int count) { return drop(w, new ItemStack(item, count), p); }
    public static ItemEntity drop(Level w, ItemStack s, Vec3 p) { var e = new ItemEntity(w, p.x(), p.y(), p.z(), s); e.setDefaultPickUpDelay(); w.addFreshEntity(e); return e; }
    public static List<Entity> entities_near(Level w, Vec3 p, double radius) { return new ArrayList<>(w.getEntities((Entity) null, new AABB(p, p).inflate(radius), x -> x.distanceToSqr(p) <= radius * radius)); }
    public static Player nearest_player(Level w, Vec3 p, @Opt("64.0") double distance) { return w.getNearestPlayer(p.x(), p.y(), p.z(), distance, false); }
    /** The first free block above the ground. */
    public static BlockPos surface(Level w, int x, int z) { return new BlockPos(x, w.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z), z); }
    public static boolean get_raining(Level w) { return w.isRaining(); }
    public static void set_raining(Level w, boolean on) { server(w, "raining").getServer().setWeatherParameters(on ? 0 : 6000, on ? 6000 : 0, on, false); }
    /** Time of day in ticks: 0 sunrise, 6000 noon, 13000 night, 18000 midnight. */
    public static int get_time(Level w) { return (int) Math.floorMod(w.getOverworldClockTime(), 24000L); }
    public static void set_time(Level w, int t) { run(server(w, "time").getServer(), "time set " + t); }
    public static boolean get_is_client(Level w) { return w.isClientSide(); }
    public static void broadcast(Level w, Component message) { broadcast(server(w, "broadcast()").getServer(), message); }

    // ---- server -------------------------------------------------------
    public static void broadcast(MinecraftServer s, Component message) { s.getPlayerList().broadcastSystemMessage(message, false); }
    /** Runs a command as the server, without the slash. */
    public static void run(MinecraftServer s, String command) { s.getCommands().performPrefixedCommand(s.createCommandSourceStack().withSuppressedOutput(), command); }
    public static List<ServerPlayer> get_players(MinecraftServer s) { return s.getPlayerList().getPlayers(); }

    // ---- positions ----------------------------------------------------
    public static BlockPos up(BlockPos p, @Opt("1") int n) { return p.above(n); }
    public static BlockPos down(BlockPos p, @Opt("1") int n) { return p.below(n); }
    public static Vec3 get_center(BlockPos p) { return Vec3.atCenterOf(p); }
    public static double distance(Entity a, Entity b) { return a.distanceTo(b); }
    public static double distance(Vec3 a, Vec3 b) { return a.distanceTo(b); }
    /** All blocks between two corners, corners included. */
    public static List<BlockPos> box_to(BlockPos a, BlockPos b) { var l = new ArrayList<BlockPos>(); for (var p : BlockPos.betweenClosed(a, b)) l.add(p.immutable()); return l; }
    /** All blocks within a radius. */
    public static List<BlockPos> sphere(BlockPos c, double radius) { int r = (int) Math.ceil(radius); var l = new ArrayList<BlockPos>(); for (var p : BlockPos.betweenClosed(c.offset(-r, -r, -r), c.offset(r, r, r))) if (p.distSqr(c) <= radius * radius) l.add(p.immutable()); return l; }

    // ---- items and blocks ---------------------------------------------
    public static String get_id(Item i) { return BuiltInRegistries.ITEM.getKey(i).toString(); }
    public static String get_id(Block b) { return BuiltInRegistries.BLOCK.getKey(b).toString(); }
    public static String get_id(EntityType<?> b) { return BuiltInRegistries.ENTITY_TYPE.getKey(b).toString(); }
    public static String get_id(ItemStack s) { return get_id(s.getItem()); }
    public static String get_name(ItemStack s) { return s.getHoverName().getString(); }
    public static void set_name(ItemStack s, String n) { s.set(DataComponents.CUSTOM_NAME, Conv.text(n)); }
    /** Uses up durability. */
    public static void wear(ItemStack s, LivingEntity holder, @Opt("1") int amount) { s.hurtAndBreak(amount, holder, InteractionHand.MAIN_HAND); }
    private static net.minecraft.nbt.CompoundTag tag(ItemStack s) { return s.getOrDefault(DataComponents.CUSTOM_DATA, CustomData.EMPTY).copyTag(); }
    /** Reads a value stored on this one stack with write(). */
    public static int read(ItemStack s, String key, int d) { return tag(s).getIntOr(key, d); }
    public static double read(ItemStack s, String key, double d) { return tag(s).getDoubleOr(key, d); }
    public static String read(ItemStack s, String key, String d) { return tag(s).getStringOr(key, d); }
    public static boolean read(ItemStack s, String key, boolean d) { return tag(s).getBooleanOr(key, d); }
    public static void write(ItemStack s, String key, int v) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putInt(key, v)); }
    public static void write(ItemStack s, String key, double v) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putDouble(key, v)); }
    public static void write(ItemStack s, String key, String v) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putString(key, v)); }
    public static void write(ItemStack s, String key, boolean v) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putBoolean(key, v)); }

    // ---- commands -----------------------------------------------------
    /** Answers the person who ran a command. */
    public static void reply(net.minecraft.commands.CommandSourceStack s, Component message) { s.sendSuccess(() -> message, false); }
    public static void error(net.minecraft.commands.CommandSourceStack s, Component message) { s.sendFailure(message); }
}
