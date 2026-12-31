package pythonite.rt;

import java.util.*;
import net.minecraft.world.entity.*;

/** Which animation of its Blockbench model an entity plays. The server tells the players' computers with an entity event. */
public final class Anim {
    static final Map<EntityType<?>, List<String>> NAMES = new HashMap<>();
    /** On the player's computer: what one entity does now, and since when. */
    static final class Now { String name; double since; float swing; double attack = -1e9, hurt = -1e9; int hurtTime; }
    static final Map<Entity, Now> NOW = new WeakHashMap<>();

    /** Called by generated code for each entity with a model. */
    public static void register(EntityType<?> type, String... names) { NAMES.put(type, List.of(names)); }
    static void play(Entity e, String name) {
        int i = NAMES.getOrDefault(e.getType(), List.of()).indexOf(name);
        if (i < 0) throw new IllegalArgumentException("this model has no animation \"" + name + "\". It has: " + String.join(", ", NAMES.getOrDefault(e.getType(), List.of())));
        if (e.level().isClientSide()) event(e, (byte) (-1 - i)); else e.level().broadcastEntityEvent(e, (byte) (-1 - i));
    }
    /** Called by the entity when an event arrives. False: it is one of the game's own. */
    public static boolean event(Entity e, byte id) {
        var names = NAMES.get(e.getType()); if (id >= 0 || names == null || -1 - id >= names.size()) return false;
        var n = NOW.computeIfAbsent(e, k -> new Now()); n.name = names.get(-1 - id); n.since = e.tickCount; return true;
    }
}
