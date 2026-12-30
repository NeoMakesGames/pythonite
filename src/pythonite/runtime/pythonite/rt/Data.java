package pythonite.rt;

import com.mojang.serialization.Codec;
import java.util.*;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.attachment.v1.*;
import net.minecraft.network.codec.ByteBufCodecs;

/** mod.data(...): a value stored on players, entities, worlds, chunks or block entities. */
@SuppressWarnings("unchecked")
public final class Data<T> {
    private final AttachmentType<T> type; private final Supplier<T> def; private final boolean mutable;
    public Data(String name, Supplier<T> def, Codec<T> codec, boolean saved, boolean synced, boolean keep) {
        this.def = def;
        Object d = def.get();
        mutable = d instanceof Collection || d instanceof Map || d instanceof net.minecraft.world.Container;
        type = AttachmentRegistry.create(Mods.id(name), b -> {
            b.initializer(def);
            if (saved) b.persistent(codec);
            if (synced) b.syncWith(ByteBufCodecs.fromCodecWithRegistries(codec), AttachmentSyncPredicate.all());
            if (keep) b.copyOnDeath();
        });
    }
    /** Lists and dicts are created on first use, so changing them in place works. */
    public T get(Object target) { var t = target(target); return mutable ? t.getAttachedOrCreate(type) : t.getAttachedOrGet(type, def); }
    public void set(Object target, T v) { target(target).setAttached(type, v); }
    public void reset(Object target) { target(target).removeAttached(type); }
    private static AttachmentTarget target(Object o) {
        if (o instanceof AttachmentTarget t) return t;
        throw new IllegalArgumentException("mod.data values can be stored on players, entities, worlds, chunks and block entities, not on " + (o == null ? "None" : o.getClass().getSimpleName()));
    }
    public static <T> Codec<List<T>> list(Codec<T> c) { return c.listOf().xmap(ArrayList::new, x -> x); }
    public static <T> Codec<Map<String, T>> dict(Codec<T> c) { return Codec.unboundedMap(Codec.STRING, c).xmap(LinkedHashMap::new, x -> x); }
}
