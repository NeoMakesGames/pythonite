package pythonite.rt;

import net.fabricmc.fabric.api.entity.event.v1.*;
import net.fabricmc.fabric.api.event.lifecycle.v1.*;
import net.fabricmc.fabric.api.event.player.*;
import net.fabricmc.fabric.api.message.v1.ServerMessageEvents;
import net.minecraft.core.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.world.*;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;

/**
 * @mod.on.name: the easy events. Each method name here is an event name, and the interface's
 * parameters are what a handler can ask for. Events with a boolean answer can be cancelled
 * by returning False. All of them run on the server.
 */
public final class Events {
    public interface Server { void call(MinecraftServer server); }
    public interface PlayerOnly { void call(ServerPlayer player); }
    public interface Respawn { void call(ServerPlayer player, ServerPlayer old_player); }
    public interface PlayerDeath { void call(ServerPlayer player, DamageSource source); }
    public interface EntityDeath { void call(LivingEntity entity, DamageSource source, Entity attacker); }
    public interface EntityHurt { boolean call(LivingEntity entity, DamageSource source, double amount, Entity attacker); }
    public interface EntityDamaged { void call(LivingEntity entity, DamageSource source, double amount, Entity attacker); }
    public interface Kill { void call(ServerPlayer player, LivingEntity target, ServerLevel world); }
    public interface Chat { boolean call(ServerPlayer player, String message); }
    public interface BlockBreak { boolean call(ServerPlayer player, ServerLevel world, BlockPos pos, BlockState state); }
    public interface BlockBroken { void call(ServerPlayer player, ServerLevel world, BlockPos pos, BlockState state); }
    public interface UseBlock { boolean call(ServerPlayer player, ServerLevel world, BlockPos pos, Direction side, InteractionHand hand); }
    public interface UseItem { boolean call(ServerPlayer player, ServerLevel world, ItemStack stack, InteractionHand hand); }
    public interface UseEntity { boolean call(ServerPlayer player, ServerLevel world, Entity target, InteractionHand hand); }
    public interface Attack { boolean call(ServerPlayer player, ServerLevel world, Entity target); }
    public interface Spawn { void call(Entity entity, ServerLevel world); }
    public interface Sleep { void call(LivingEntity entity, BlockPos pos); }
    public interface ChangeWorld { void call(ServerPlayer player, ServerLevel world, ServerLevel old_world); }

    public static void server_start(Server h) { ServerLifecycleEvents.SERVER_STARTED.register(h::call); }
    public static void server_stop(Server h) { ServerLifecycleEvents.SERVER_STOPPING.register(h::call); }
    public static void tick(Server h) {
        var safe = new Clock.Safe("A @mod.on.tick function");
        ServerTickEvents.END_SERVER_TICK.register(s -> { try { h.call(s); } catch (Throwable t) { safe.failed(t); } });
    }
    public static void player_join(PlayerOnly h) { ServerPlayerEvents.JOIN.register(h::call); }
    public static void player_leave(PlayerOnly h) { ServerPlayerEvents.LEAVE.register(h::call); }
    public static void player_respawn(Respawn h) { ServerPlayerEvents.AFTER_RESPAWN.register((o, n, alive) -> h.call(n, o)); }
    public static void player_death(PlayerDeath h) { ServerLivingEntityEvents.AFTER_DEATH.register((e, s) -> { if (e instanceof ServerPlayer p) h.call(p, s); }); }
    public static void player_change_world(ChangeWorld h) { ServerEntityLevelChangeEvents.AFTER_PLAYER_CHANGE_LEVEL.register((p, from, to) -> h.call(p, to, from)); }
    public static void entity_death(EntityDeath h) { ServerLivingEntityEvents.AFTER_DEATH.register((e, s) -> h.call(e, s, s.getEntity())); }
    /** Before damage; return False to prevent it. */
    public static void entity_hurt(EntityHurt h) { ServerLivingEntityEvents.ALLOW_DAMAGE.register((e, s, a) -> h.call(e, s, a, s.getEntity())); }
    public static void entity_damaged(EntityDamaged h) { ServerLivingEntityEvents.AFTER_DAMAGE.register((e, s, base, a, blocked) -> h.call(e, s, a, s.getEntity())); }
    public static void player_kill(Kill h) { ServerEntityCombatEvents.AFTER_KILLED_OTHER_ENTITY.register((w, e, t, s) -> { if (e instanceof ServerPlayer p) h.call(p, t, w); }); }
    /** Return False to hide the message. */
    public static void chat(Chat h) { ServerMessageEvents.ALLOW_CHAT_MESSAGE.register((m, p, t) -> h.call(p, m.signedContent())); }
    /** Before a block breaks; return False to prevent it. */
    public static void block_break(BlockBreak h) { PlayerBlockBreakEvents.BEFORE.register((w, p, pos, st, be) -> !(p instanceof ServerPlayer s) || !(w instanceof ServerLevel l) || h.call(s, l, pos, st)); }
    public static void block_broken(BlockBroken h) { PlayerBlockBreakEvents.AFTER.register((w, p, pos, st, be) -> { if (p instanceof ServerPlayer s && w instanceof ServerLevel l) h.call(s, l, pos, st); }); }
    /** Right-clicking a block; return False to stop it. */
    public static void use_block(UseBlock h) { UseBlockCallback.EVENT.register((p, w, hand, hit) -> !(p instanceof ServerPlayer s) || !(w instanceof ServerLevel l) || p.isSpectator() || h.call(s, l, hit.getBlockPos(), hit.getDirection(), hand) ? InteractionResult.PASS : InteractionResult.FAIL); }
    public static void use_item(UseItem h) { UseItemCallback.EVENT.register((p, w, hand) -> !(p instanceof ServerPlayer s) || !(w instanceof ServerLevel l) || p.isSpectator() || h.call(s, l, p.getItemInHand(hand), hand) ? InteractionResult.PASS : InteractionResult.FAIL); }
    public static void use_entity(UseEntity h) { UseEntityCallback.EVENT.register((p, w, hand, e, hit) -> !(p instanceof ServerPlayer s) || !(w instanceof ServerLevel l) || p.isSpectator() || h.call(s, l, e, hand) ? InteractionResult.PASS : InteractionResult.FAIL); }
    public static void attack_entity(Attack h) { AttackEntityCallback.EVENT.register((p, w, hand, e, hit) -> !(p instanceof ServerPlayer s) || !(w instanceof ServerLevel l) || p.isSpectator() || h.call(s, l, e) ? InteractionResult.PASS : InteractionResult.FAIL); }
    /** An entity enters the world: spawned, or loaded with its chunk. */
    public static void entity_load(Spawn h) { ServerEntityEvents.ENTITY_LOAD.register(h::call); }
    public static void sleep(Sleep h) { EntitySleepEvents.START_SLEEPING.register(h::call); }
    public static void wake_up(Sleep h) { EntitySleepEvents.STOP_SLEEPING.register(h::call); }
}
