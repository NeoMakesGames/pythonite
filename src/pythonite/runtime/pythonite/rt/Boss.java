package pythonite.rt;

import java.util.*;
import net.fabricmc.fabric.api.event.lifecycle.v1.*;
import net.fabricmc.fabric.api.networking.v1.EntityTrackingEvents;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.world.BossEvent;
import net.minecraft.world.entity.*;

/** The health bar of @mod.entity(boss_bar=...). Players near the creature see it, and the creature never despawns. */
public final class Boss {
    private static final Map<EntityType<?>, BossEvent.BossBarColor> COLORS = new HashMap<>();
    private static final Map<Entity, ServerBossEvent> BARS = new HashMap<>();

    /** Called by generated code for each creature with a boss bar. */
    public static void register(EntityType<?> type, BossEvent.BossBarColor color) {
        if (COLORS.isEmpty()) listen();
        COLORS.put(type, color);
    }
    private static void listen() {
        ServerEntityEvents.ENTITY_LOAD.register((e, level) -> { if (e instanceof Mob m && COLORS.containsKey(e.getType())) m.setPersistenceRequired(); });
        ServerEntityEvents.ENTITY_UNLOAD.register((e, level) -> { var bar = BARS.remove(e); if (bar != null) bar.removeAllPlayers(); });
        EntityTrackingEvents.START_TRACKING.register((e, player) -> {
            var color = COLORS.get(e.getType());
            if (color != null && e instanceof LivingEntity) BARS.computeIfAbsent(e, k -> new ServerBossEvent(k.getUUID(), k.getDisplayName(), color, BossEvent.BossBarOverlay.PROGRESS)).addPlayer(player);
        });
        EntityTrackingEvents.STOP_TRACKING.register((e, player) -> { var bar = BARS.get(e); if (bar != null) bar.removePlayer(player); });
        ServerTickEvents.END_SERVER_TICK.register(server -> BARS.forEach((e, bar) -> {
            var l = (LivingEntity) e;
            bar.setProgress(l.getHealth() / l.getMaxHealth()); bar.setName(l.getDisplayName());
        }));
    }
}
