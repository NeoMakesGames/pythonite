package pythonite.rt;

import net.minecraft.core.*;
import net.minecraft.core.particles.*;
import net.minecraft.core.registries.*;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.*;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.item.*;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/** Conversions the compiler inserts: "text" to a Component, "minecraft:stone" to a Block, (x, y, z) to a position... */
public final class Conv {
    public static Component text(String s) { return s == null ? null : Component.literal(s.replaceAll("(?<!&)&([0-9a-fk-orA-FK-OR])", "\u00a7$1").replaceAll("&&([0-9a-fk-orA-FK-OR])", "&$1")); }
    public static Identifier id(String s) { return Identifier.parse(s); }

    static <T> T find(Registry<T> r, String id, String what) {
        var i = Identifier.tryParse(id);
        if (i == null || !r.containsKey(i)) throw new IllegalArgumentException("there is no " + what + " called \"" + id + "\"");
        return r.getValue(i);
    }
    static <T> Holder<T> holder(Registry<T> r, String id, String what) { return r.wrapAsHolder(find(r, id, what)); }

    public static Item item(String s) { return find(BuiltInRegistries.ITEM, s, "item"); }
    public static Block block(String s) { return find(BuiltInRegistries.BLOCK, s, "block"); }
    public static BlockState state(String s) { return block(s).defaultBlockState(); }
    public static BlockState state(Block b) { return b.defaultBlockState(); }
    public static Block block(BlockState b) { return b.getBlock(); }
    public static ItemStack stack(ItemLike i) { return new ItemStack(i); }
    public static ItemStack stack(String s) { return new ItemStack(item(s)); }
    public static EntityType<?> entity(String s) { return find(BuiltInRegistries.ENTITY_TYPE, s, "entity"); }
    public static SoundEvent sound(String s) { return SoundEvent.createVariableRangeEvent(id(s)); }
    public static SoundEvent sound(Holder<SoundEvent> s) { return s.value(); }
    public static Holder<SoundEvent> soundHolder(String s) { return Holder.direct(sound(s)); }
    public static Holder<SoundEvent> soundHolder(SoundEvent s) { return Holder.direct(s); }
    public static Holder<MobEffect> effect(String s) { return holder(BuiltInRegistries.MOB_EFFECT, s, "effect"); }
    public static Holder<MobEffect> effect(MobEffect e) { return BuiltInRegistries.MOB_EFFECT.wrapAsHolder(e); }
    public static Holder<Attribute> attribute(String s) { return holder(BuiltInRegistries.ATTRIBUTE, s, "attribute"); }
    public static ParticleOptions particle(String s) {
        if (find(BuiltInRegistries.PARTICLE_TYPE, s, "particle") instanceof SimpleParticleType p) return p;
        throw new IllegalArgumentException("the particle \"" + s + "\" needs extra options; build it with its Java class");
    }
    public static Vec3 vec(Vec3i p) { return Vec3.atCenterOf(p); }
    public static Vec3 vec(Py.T3<? extends Number, ? extends Number, ? extends Number> t) { return new Vec3(t.a().doubleValue(), t.b().doubleValue(), t.c().doubleValue()); }
    public static BlockPos pos(Position p) { return BlockPos.containing(p); }
    public static BlockPos pos(Py.T3<? extends Number, ? extends Number, ? extends Number> t) { return BlockPos.containing(t.a().doubleValue(), t.b().doubleValue(), t.c().doubleValue()); }
    public static Holder<Block> holder(Block b) { return BuiltInRegistries.BLOCK.wrapAsHolder(b); }
    public static Holder<Item> holder(Item b) { return BuiltInRegistries.ITEM.wrapAsHolder(b); }
}
