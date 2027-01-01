package pythonite.rt;

import com.mojang.serialization.Codec;
import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.*;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.fabricmc.fabric.api.event.player.PlayerBlockBreakEvents;
import net.minecraft.core.*;
import net.minecraft.core.registries.*;
import net.minecraft.resources.*;
import net.minecraft.server.level.*;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.*;
import net.minecraft.world.item.*;
import net.minecraft.world.item.enchantment.*;
import net.minecraft.world.item.enchantment.effects.EnchantmentEntityEffect;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * The enchantment behind mod.enchantment(...). What it is (levels, items, rarity) is a JSON file in the mod; this holds
 * what it does. Handlers run on the server only.
 */
public final class EasyEnchantment {
    public interface Hit { void call(LivingEntity attacker, ServerLevel world, ItemStack stack, LivingEntity target, int level); }
    public interface Hurt { void call(LivingEntity entity, ServerLevel world, ItemStack stack, DamageSource source, Entity attacker, double amount, int level); }
    public interface Kill { void call(LivingEntity attacker, ServerLevel world, ItemStack stack, LivingEntity target, int level); }
    public interface Mine { void call(ServerPlayer player, ServerLevel world, ItemStack stack, BlockPos pos, BlockState state, int level); }
    public interface Tick { void call(LivingEntity entity, ServerLevel world, ItemStack stack, EquipmentSlot slot, int level); }

    public Hit on_hit; public Hurt on_hurt; public Kill on_kill; public Mine on_mine; public Tick on_tick;
    private final ResourceKey<Enchantment> key;
    private final int every;

    private static final Map<Identifier, EasyEnchantment> ALL = new LinkedHashMap<>();
    /** An enchantment whose handler is running now, so that damage it deals does not start it again. */
    private static final Set<EasyEnchantment> BUSY = new HashSet<>();

    private EasyEnchantment(Identifier id, int every) { key = ResourceKey.create(Registries.ENCHANTMENT, id); this.every = Math.max(1, every); }

    /** every: ticks between two calls of on_tick. */
    public static EasyEnchantment create(String name, int every) {
        if (ALL.isEmpty()) start();
        var e = new EasyEnchantment(Mods.id(name), every);
        ALL.put(e.key.identifier(), e);
        return e;
    }

    public String id() { return key.identifier().toString(); }

    /** The enchantment as the game knows it, while a world is running. */
    public Holder<Enchantment> holder() {
        var server = Clock.server();
        if (server == null) throw new IllegalStateException("enchantments exist only while a world is running");
        return server.registryAccess().lookupOrThrow(Registries.ENCHANTMENT).getOrThrow(key);
    }
    public int level_of(ItemStack stack) {
        for (var e : stack.getEnchantments().entrySet()) if (e.getKey().is(key)) return e.getIntValue();
        return 0;
    }
    /** The highest level on what the entity holds and wears, counting only the slots where it works. */
    public int level_of(LivingEntity entity) {
        int best = 0;
        for (var slot : EquipmentSlot.values()) best = Math.max(best, level_in(entity, slot));
        return best;
    }
    private int level_in(LivingEntity entity, EquipmentSlot slot) {
        for (var e : entity.getItemBySlot(slot).getEnchantments().entrySet())
            if (e.getKey().is(key)) return e.getKey().value().matchingSlot(slot) ? e.getIntValue() : 0;
        return 0;
    }
    public ItemStack put_on(ItemStack stack, int level) { stack.enchant(holder(), level); return stack; }
    public ItemStack book(int level) { return EnchantmentHelper.createBook(new EnchantmentInstance(holder(), level)); }

    private void run(Runnable handler) {
        if (!BUSY.add(this)) return;
        try { handler.run(); }
        catch (Throwable t) { Py.LOG.error("The enchantment " + id() + " failed", t); }
        finally { BUSY.remove(this); }
    }

    /** The part of the enchantment's JSON that calls back into the mod, for what Minecraft itself notices: hits and ticks. */
    public record Call(Identifier enchantment, String event) implements EnchantmentEntityEffect {
        public static final MapCodec<Call> CODEC = RecordCodecBuilder.mapCodec(i -> i.group(
            Identifier.CODEC.fieldOf("enchantment").forGetter(Call::enchantment), Codec.STRING.fieldOf("event").forGetter(Call::event)).apply(i, Call::new));

        @Override public void apply(ServerLevel world, int level, EnchantedItemInUse item, Entity entity, Vec3 pos) {
            var e = ALL.get(enchantment);
            if (e == null) return;
            if (event.equals("hit")) {
                var attacker = item.owner();
                if (e.on_hit != null && attacker != null && entity instanceof LivingEntity target)
                    e.run(() -> e.on_hit.call(attacker, world, item.itemStack(), target, level));
            } else if (e.on_tick != null && entity instanceof LivingEntity wearer && wearer.tickCount % e.every == 0) {
                e.run(() -> e.on_tick.call(wearer, world, item.itemStack(), item.inSlot(), level));
            }
        }
        @Override public MapCodec<Call> codec() { return CODEC; }
    }

    private static void start() {
        Registry.register(BuiltInRegistries.ENCHANTMENT_ENTITY_EFFECT_TYPE, Mods.id("pythonite"), Call.CODEC);
        ServerLivingEntityEvents.AFTER_DAMAGE.register((entity, source, base, amount, blocked) -> { if (!blocked) hurt(entity, source, amount); });
        ServerLivingEntityEvents.AFTER_DEATH.register((entity, source) -> {
            var weapon = source.getWeaponItem();
            if (weapon == null || !(source.getEntity() instanceof LivingEntity attacker) || !(entity.level() instanceof ServerLevel world)) return;
            for (var e : ALL.values()) {
                int level = e.on_kill == null ? 0 : e.level_of(weapon);
                if (level > 0) e.run(() -> e.on_kill.call(attacker, world, weapon, entity, level));
            }
        });
        PlayerBlockBreakEvents.AFTER.register((world, player, pos, state, be) -> {
            if (!(player instanceof ServerPlayer p) || !(world instanceof ServerLevel l)) return;
            var tool = p.getMainHandItem();
            for (var e : ALL.values()) {
                int level = e.on_mine == null ? 0 : e.level_in(p, EquipmentSlot.MAINHAND);
                if (level > 0) e.run(() -> e.on_mine.call(p, l, tool, pos, state, level));
            }
        });
    }

    private static void hurt(LivingEntity entity, DamageSource source, float amount) {
        if (!(entity.level() instanceof ServerLevel world)) return;
        for (var e : ALL.values()) {
            if (e.on_hurt == null) continue;
            // the piece with the highest level, so that four pieces do not run it four times
            int best = 0;
            ItemStack stack = ItemStack.EMPTY;
            for (var slot : EquipmentSlot.values()) {
                int level = e.level_in(entity, slot);
                if (level > best) { best = level; stack = entity.getItemBySlot(slot); }
            }
            int level = best;
            var piece = stack;
            if (level > 0) e.run(() -> e.on_hurt.call(entity, world, piece, source, source.getEntity(), amount, level));
        }
    }
}
