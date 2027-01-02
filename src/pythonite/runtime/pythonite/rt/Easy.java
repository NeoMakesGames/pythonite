package pythonite.rt;

import java.util.*;
import net.minecraft.core.*;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.*;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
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
import net.minecraft.world.level.block.Blocks;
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

    private static final Set<String> SKIPPED = new HashSet<>();
    /** On the player's computer there is nothing to add: die(), tick() and others run there too, and the server's entity appears by itself. */
    private static boolean onlyOnPlayersComputer(Level l, String what) {
        if (!l.isClientSide()) return false;
        if (SKIPPED.add(what)) System.out.println("[pythonite] " + what + " did nothing on the player's computer; the server does it. Check world.is_client to skip your own code there too.");
        return true;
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
    /** Does the player carry at least this many of an item? */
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
    /** Fills the food bar. A full bar is 20. */
    public static void feed(Player p, int food, @Opt("0.6") double saturation) { p.getFoodData().eat(food, (float) saturation); }
    /** The food bar, from 0 to 20. */
    public static int get_food(Player p) { return p.getFoodData().getFoodLevel(); }
    public static void set_food(Player p, int v) { p.getFoodData().setFoodLevel(v); }
    /** Gives experience points. */
    public static void give_xp(Player p, int points) { p.giveExperiencePoints(points); }
    /** The stack in the main hand. */
    public static ItemStack get_held_item(Player p) { return p.getMainHandItem(); }
    /** Is it holding the sneak key? */
    public static boolean get_sneaking(Entity p) { return p.isShiftKeyDown(); }
    /** Is it sprinting? */
    public static boolean get_sprinting(Entity p) { return p.isSprinting(); }
    /** Is the player in creative mode? */
    public static boolean get_creative(Player p) { return p.isCreative(); }
    /** Stops an item from being used for a while. */
    public static void set_cooldown(Player p, ItemLike item, double seconds) { p.getCooldowns().addCooldown(new ItemStack(item), (int) (seconds * 20)); }
    /** Is the item cooling down? */
    public static boolean on_cooldown(Player p, ItemLike item) { return p.getCooldowns().isOnCooldown(new ItemStack(item)); }

    // ---- entities -----------------------------------------------------
    /** The name as text. Set it to give a name tag. */
    public static String get_name(Entity e) { return e.getName().getString(); }
    public static void set_name(Entity e, String name) { e.setCustomName(Conv.text(name)); e.setCustomNameVisible(name != null && !name.isEmpty()); }
    /** The exact position of the feet. Set it to teleport. */
    public static Vec3 get_pos(Entity e) { return e.position(); }
    public static void set_pos(Entity e, Vec3 pos) { teleport(e, pos); }
    /** The block the entity is in. */
    public static BlockPos get_block_pos(Entity e) { return e.blockPosition(); }
    /** The world it is in. */
    public static Level get_world(Entity e) { return e.level(); }
    /** The world the player is in. */
    public static ServerLevel get_world(ServerPlayer e) { return e.level(); }
    /** The direction it looks, one block long. Multiply it to reach further. */
    public static Vec3 get_look(Entity e) { return e.getLookAngle(); }
    /** How it moves, in blocks per tick. */
    public static Vec3 get_velocity(Entity e) { return e.getDeltaMovement(); }
    public static void set_velocity(Entity e, Vec3 velocity) {
        e.setDeltaMovement(velocity); e.needsSync = true;
        if (e instanceof ServerPlayer s) s.connection.send(new ClientboundSetEntityMotionPacket(s));
    }
    /** Pushes an entity; launch(0, 1, 0) throws it up. */
    public static void launch(Entity e, double x, double y, double z) { set_velocity(e, e.getDeltaMovement().add(x, y, z)); }
    /** Moves it to a position. */
    public static void teleport(Entity e, Vec3 pos) { e.teleportTo(pos.x(), pos.y(), pos.z()); }
    /** Moves it to a position. */
    public static void teleport(Entity e, double x, double y, double z) { e.teleportTo(x, y, z); }
    /** Moves it to another world. */
    public static void teleport(Entity e, ServerLevel world, Vec3 pos) { e.teleportTo(world, pos.x(), pos.y(), pos.z(), Set.of(), e.getYRot(), e.getXRot(), true); }
    /**
     * Takes it to another world and puts it on the ground there: player.go_to(RUBY_WORLD), player.go_to("overworld").
     * It arrives above or below where it was. Where there is no ground at all, it gets a small platform.
     */
    public static void go_to(Entity e, ResourceKey<Level> world) {
        var from = server(e.level(), "go_to()");
        var to = from.getServer().getLevel(world);
        if (to == null) throw new IllegalArgumentException("there is no world " + world.identifier() + " (a new dimension appears after the game is started again, and the worlds of @mod.test have none)");
        double scale = from.dimensionType().coordinateScale() / to.dimensionType().coordinateScale();
        var at = to.getWorldBorder().clampToBounds(e.getX() * scale, e.getY(), e.getZ() * scale);
        var spot = ground(to, at.getX(), at.getZ());
        e.teleportTo(to, spot.getX() + 0.5, spot.getY(), spot.getZ() + 0.5, Set.of(), e.getYRot(), e.getXRot(), true);
    }
    /** Takes it to "overworld", "nether", "end" or one of your dimensions by its id, and puts it on the ground there. */
    public static void go_to(Entity e, String world) {
        var id = switch (world) { case "nether" -> "the_nether"; case "end" -> "the_end"; default -> world; };
        var known = Identifier.tryParse(id.contains(":") || id.equals("overworld") || id.startsWith("the_") ? id : Mods.MOD + ":" + id);
        if (known == null) throw new IllegalArgumentException("there is no world " + world);
        go_to(e, ResourceKey.create(Registries.DIMENSION, known));
    }
    /** The nearest free place with something to stand on. */
    static BlockPos ground(ServerLevel l, int x, int z) {
        for (int ring = 0; ring <= 6; ring++)
            for (int dx = -ring; dx <= ring; dx++)
                for (int dz = -ring; dz <= ring; dz++) {
                    if (Math.max(Math.abs(dx), Math.abs(dz)) != ring) continue;
                    var p = new BlockPos.MutableBlockPos(x + dx * 8, 0, z + dz * 8);
                    l.getChunk(p.getX() >> 4, p.getZ() >> 4);
                    // from the sky down; under a roof, from below the roof
                    int top = l.dimensionType().hasCeiling() ? l.getMinY() + l.dimensionType().logicalHeight() - 2
                        : l.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, p.getX(), p.getZ());
                    for (int y = top; y > l.getMinY(); y--) {
                        p.setY(y);
                        var under = l.getBlockState(p.below());
                        // under a roof only solid ground will do; under the sky, floating on water is fine too
                        if (under.isAir() || under.getFluidState().is(FluidTags.LAVA)) continue;
                        if (!l.dimensionType().hasCeiling() && under.is(BlockTags.LOGS)) break;      // not on top of a tree
                        if (l.dimensionType().hasCeiling() && under.getCollisionShape(l, p.below()).isEmpty()) continue;
                        if (free(l, p) && free(l, p.above()) && !lavaNear(l, p)) return p.immutable();
                        if (!l.dimensionType().hasCeiling()) break;
                    }
                }
        var p = new BlockPos(x, Math.max(l.getMinY() + 1, Math.min(100, l.getMinY() + l.getHeight() - 3)), z);
        for (int dx = -1; dx <= 1; dx++)
            for (int dz = -1; dz <= 1; dz++) l.setBlockAndUpdate(p.offset(dx, -1, dz), Blocks.COBBLESTONE.defaultBlockState());
        l.setBlockAndUpdate(p, Blocks.AIR.defaultBlockState());
        l.setBlockAndUpdate(p.above(), Blocks.AIR.defaultBlockState());
        return p;
    }
    private static boolean lavaNear(ServerLevel l, BlockPos p) {
        for (var near : BlockPos.betweenClosed(p.offset(-2, -1, -2), p.offset(2, 2, 2)))
            if (l.getFluidState(near).is(FluidTags.LAVA)) return true;
        return false;
    }
    private static boolean free(ServerLevel l, BlockPos p) {
        var s = l.getBlockState(p);
        return s.getCollisionShape(l, p).isEmpty() && s.getFluidState().isEmpty();
    }
    /** Sets it on fire. */
    public static void set_on_fire(Entity e, double seconds) { e.igniteForSeconds((float) seconds); }
    /** Hurts an entity by an amount (2 is one heart). */
    public static boolean damage(Entity e, double amount, @Opt("null") Entity by) {
        var l = server(e.level(), "damage()"); var s = l.damageSources();
        var src = by instanceof Player p ? s.playerAttack(p) : by instanceof LivingEntity m ? s.mobAttack(m) : s.generic();
        return e.hurtServer(l, src, (float) amount);
    }
    /** Kills it. */
    public static void kill(Entity e) { e.kill(server(e.level(), "kill()")); }
    /** Every other entity within a distance. */
    public static List<Entity> nearby(Entity e, double radius) { var l = e.level().getEntities(e, e.getBoundingBox().inflate(radius), x -> x.distanceToSqr(e) <= radius * radius); return new ArrayList<>(l); }
    /** Every other entity of one type within a distance: player.nearby(10, Zombie). */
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
    /** Reads an attribute such as "attack_damage". */
    public static double get_attribute(LivingEntity e, Holder<Attribute> attribute) { return e.getAttributeValue(attribute); }
    /** Changes the base value of an attribute such as "max_health" or "scale". */
    public static void set_attribute(LivingEntity e, Holder<Attribute> attribute, double value) { var i = e.getAttribute(attribute); if (i == null) throw new IllegalArgumentException("this entity does not have that attribute"); i.setBaseValue(value); }

    /** Fires a projectile where the entity looks: player.shoot("snowball", speed=2). */
    public static <T extends Entity> T shoot(LivingEntity e, EntityType<T> type, @Opt("1.5") double speed) {
        boolean client = onlyOnPlayersComputer(e.level(), "shoot()");
        T shot = type.create(e.level(), EntitySpawnReason.EVENT);
        if (shot == null) throw new IllegalStateException("this entity can't be spawned here");
        var from = e.getEyePosition().add(e.getLookAngle().scale(0.6));
        shot.snapTo(from.x(), from.y() - 0.1, from.z(), e.getYRot(), e.getXRot());
        if (shot instanceof net.minecraft.world.entity.projectile.Projectile p) { p.setOwner(e); p.shoot(e.getLookAngle().x(), e.getLookAngle().y(), e.getLookAngle().z(), (float) speed, 0f); }
        else shot.setDeltaMovement(e.getLookAngle().scale(speed));
        if (!client) server(e.level(), "shoot()").addFreshEntity(shot);
        return shot;
    }

    /** Plays an animation of its Blockbench model once: self.play("roar"). */
    public static void play(Entity e, String animation) { Anim.play(e, animation); }

    // ---- worlds -------------------------------------------------------
    /** The block at a position. */
    public static Block get_block(BlockGetter w, BlockPos pos) { return w.getBlockState(pos).getBlock(); }
    /** The block and its state (direction, lit...) at a position. */
    public static BlockState get_state(BlockGetter w, BlockPos pos) { return w.getBlockState(pos); }
    /** Places a block. */
    public static boolean set_block(LevelWriter w, BlockPos pos, BlockState state) { return w.setBlock(pos, state, 3); }
    /** Breaks a block, with its particles and drops. */
    public static boolean break_block(Level w, BlockPos pos, @Opt("true") boolean drop) { return w.destroyBlock(pos, drop); }
    /** Fills the box between two corners. Returns how many blocks changed. */
    public static int fill(Level w, BlockPos corner, BlockPos other_corner, BlockState state) { int n = 0; for (var p : BlockPos.betweenClosed(corner, other_corner)) if (w.setBlock(p, state, 3)) n++; return n; }
    /** Is there no block? */
    public static boolean is_air(BlockGetter w, BlockPos pos) { return w.getBlockState(pos).isAir(); }
    /** Spawns an entity and returns it. */
    public static <T extends Entity> T spawn(Level w, EntityType<T> type, Vec3 pos) {
        boolean client = onlyOnPlayersComputer(w, "spawn()");
        T e = type.create(w, EntitySpawnReason.EVENT);
        if (e == null) throw new IllegalStateException("this entity can't be spawned here");
        e.snapTo(pos.x(), pos.y(), pos.z());
        if (client) return e;       // yours to change, but not in the world
        var l = server(w, "spawn()");
        if (e instanceof Mob m) m.finalizeSpawn(l, l.getCurrentDifficultyAt(BlockPos.containing(pos)), EntitySpawnReason.EVENT, null);
        l.addFreshEntity(e);
        return e;
    }
    /** Strikes lightning. harmless=True only shows it. */
    public static void strike_lightning(Level w, Vec3 pos, @Opt("false") boolean harmless) {
        if (onlyOnPlayersComputer(w, "strike_lightning()")) return;
        var l = server(w, "strike_lightning()");
//#if < 26.2
        var b = EntityType.LIGHTNING_BOLT.create(l, EntitySpawnReason.EVENT);
//#else
        var b = EntityTypes.LIGHTNING_BOLT.create(l, EntitySpawnReason.EVENT);
//#end
        b.snapTo(pos.x(), pos.y(), pos.z()); b.setVisualOnly(harmless); l.addFreshEntity(b);
    }
    /** Makes an explosion. A creeper's power is 3, TNT's is 4. */
    public static void explosion(Level w, Vec3 pos, @Opt("4.0") double power, @Opt("false") boolean fire, @Opt("true") boolean break_blocks) {
        w.explode(null, pos.x(), pos.y(), pos.z(), (float) power, fire, break_blocks ? Level.ExplosionInteraction.TNT : Level.ExplosionInteraction.NONE);
    }
    /** Plays a sound that players nearby hear. */
    public static void sound(Level w, SoundEvent sound, Vec3 pos, @Opt("1.0") double volume, @Opt("1.0") double pitch) { w.playSound(null, pos.x(), pos.y(), pos.z(), sound, SoundSource.NEUTRAL, (float) volume, (float) pitch); }
    /** Shows particles. */
    public static void particles(Level w, ParticleOptions particle, Vec3 pos, @Opt("10") int count, @Opt("0.5") double spread, @Opt("0.0") double speed, @Opt("false") boolean far) {
        if (w instanceof ServerLevel l) l.sendParticles(particle, far, far, pos.x(), pos.y(), pos.z(), count, spread, spread, spread, speed);
        else for (int i = 0; i < count; i++) w.addParticle(particle, pos.x() + (Math.random() - .5) * 2 * spread, pos.y() + (Math.random() - .5) * 2 * spread, pos.z() + (Math.random() - .5) * 2 * spread, 0, speed, 0);
    }
    /** Drops an item on the ground. */
    public static ItemEntity drop(Level w, ItemLike item, Vec3 pos, @Opt("1") int count) { return drop(w, new ItemStack(item, count), pos); }
    /** Drops a stack on the ground. */
    public static ItemEntity drop(Level w, ItemStack stack, Vec3 pos) { var e = new ItemEntity(w, pos.x(), pos.y(), pos.z(), stack); e.setDefaultPickUpDelay(); w.addFreshEntity(e); return e; }
    /** Every entity within a distance of a position. */
    public static List<Entity> entities_near(Level w, Vec3 pos, double radius) { return new ArrayList<>(w.getEntities((Entity) null, new AABB(pos, pos).inflate(radius), x -> x.distanceToSqr(pos) <= radius * radius)); }
    /** The closest player, or None. */
    public static Player nearest_player(Level w, Vec3 pos, @Opt("64.0") double distance) { return w.getNearestPlayer(pos.x(), pos.y(), pos.z(), distance, false); }
    /** The first free block above the ground. */
    public static BlockPos surface(Level w, int x, int z) { return new BlockPos(x, w.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z), z); }
    /** Is it raining? Set it to change the weather. */
    public static boolean get_raining(Level w) { return w.isRaining(); }
    public static void set_raining(Level w, boolean on) { server(w, "raining").getServer().setWeatherParameters(on ? 0 : 6000, on ? 6000 : 0, on, false); }
    /** Time of day in ticks: 0 sunrise, 6000 noon, 13000 night, 18000 midnight. */
    public static int get_time(Level w) { return (int) Math.floorMod(w.getOverworldClockTime(), 24000L); }
    public static void set_time(Level w, int t) { run(server(w, "time").getServer(), "time set " + t); }
    /** Is this the player's own copy of the world? Change things only when it is False. */
    public static boolean get_is_client(Level w) { return w.isClientSide(); }
    /** Shows a message to everyone. */
    public static void broadcast(Level w, Component message) { broadcast(server(w, "broadcast()").getServer(), message); }

    // ---- server -------------------------------------------------------
    /** Shows a message to everyone. */
    public static void broadcast(MinecraftServer s, Component message) { s.getPlayerList().broadcastSystemMessage(message, false); }
    /** Runs a command as the server, without the slash. */
    public static void run(MinecraftServer s, String command) { s.getCommands().performPrefixedCommand(s.createCommandSourceStack().withSuppressedOutput(), command); }
    /** Everyone who is online. */
    public static List<ServerPlayer> get_players(MinecraftServer s) { return s.getPlayerList().getPlayers(); }

    // ---- positions ----------------------------------------------------
    /** The position n blocks above. */
    public static BlockPos up(BlockPos p, @Opt("1") int n) { return p.above(n); }
    /** The position n blocks below. */
    public static BlockPos down(BlockPos p, @Opt("1") int n) { return p.below(n); }
    /** The middle of the block. */
    public static Vec3 get_center(BlockPos p) { return Vec3.atCenterOf(p); }
    /** How far away something else is. */
    public static double distance(Entity a, Entity other) { return a.distanceTo(other); }
    /** How far away something else is. */
    public static double distance(Vec3 a, Vec3 other) { return a.distanceTo(other); }
    /** How far away something else is. */
    public static double distance(BlockPos a, Vec3 other) { return Vec3.atCenterOf(a).distanceTo(other); }
    /** All blocks between two corners, corners included. */
    public static List<BlockPos> box_to(BlockPos a, BlockPos corner) { var l = new ArrayList<BlockPos>(); for (var p : BlockPos.betweenClosed(a, corner)) l.add(p.immutable()); return l; }
    /** All blocks within a radius. */
    public static List<BlockPos> sphere(BlockPos c, double radius) { int r = (int) Math.ceil(radius); var l = new ArrayList<BlockPos>(); for (var p : BlockPos.betweenClosed(c.offset(-r, -r, -r), c.offset(r, r, r))) if (p.distSqr(c) <= radius * radius) l.add(p.immutable()); return l; }

    // ---- items and blocks ---------------------------------------------
    /** Its id, such as "minecraft:stick". */
    public static String get_id(Item i) { return BuiltInRegistries.ITEM.getKey(i).toString(); }
    /** Its id, such as "minecraft:stone". */
    public static String get_id(Block b) { return BuiltInRegistries.BLOCK.getKey(b).toString(); }
    /** Its id, such as "minecraft:pig". */
    public static String get_id(EntityType<?> b) { return BuiltInRegistries.ENTITY_TYPE.getKey(b).toString(); }
    /** The id of the item. */
    public static String get_id(ItemStack s) { return get_id(s.getItem()); }
    /** The name as text. Set it to rename the item. */
    public static String get_name(ItemStack s) { return s.getHoverName().getString(); }
    public static void set_name(ItemStack s, String n) { s.set(DataComponents.CUSTOM_NAME, Conv.text(n)); }
    /** Uses up durability. */
    public static void wear(ItemStack s, LivingEntity holder, @Opt("1") int amount) { s.hurtAndBreak(amount, holder, InteractionHand.MAIN_HAND); }
    private static net.minecraft.nbt.CompoundTag tag(ItemStack s) { return s.getOrDefault(DataComponents.CUSTOM_DATA, CustomData.EMPTY).copyTag(); }
    /** Reads a value stored on this one stack with write(). */
    public static int read(ItemStack s, String key, int fallback) { return tag(s).getIntOr(key, fallback); }
    public static double read(ItemStack s, String key, double fallback) { return tag(s).getDoubleOr(key, fallback); }
    public static String read(ItemStack s, String key, String fallback) { return tag(s).getStringOr(key, fallback); }
    public static boolean read(ItemStack s, String key, boolean fallback) { return tag(s).getBooleanOr(key, fallback); }
    /** Stores a value on this one stack. */
    public static void write(ItemStack s, String key, int value) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putInt(key, value)); }
    public static void write(ItemStack s, String key, double value) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putDouble(key, value)); }
    public static void write(ItemStack s, String key, String value) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putString(key, value)); }
    public static void write(ItemStack s, String key, boolean value) { CustomData.update(DataComponents.CUSTOM_DATA, s, t -> t.putBoolean(key, value)); }

    // ---- commands -----------------------------------------------------
    /** Answers the person who ran a command. */
    public static void reply(net.minecraft.commands.CommandSourceStack s, Component message) { s.sendSuccess(() -> message, false); }
    /** Answers with a red error message. */
    public static void error(net.minecraft.commands.CommandSourceStack s, Component message) { s.sendFailure(message); }
}
