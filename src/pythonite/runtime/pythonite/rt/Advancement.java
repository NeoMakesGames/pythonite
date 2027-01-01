package pythonite.rt;

import java.util.*;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.advancements.AdvancementProgress;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;

/** An advancement of this mod, made with mod.advancement. Its file is in data/. */
public final class Advancement {
    public interface Earned { void call(ServerPlayer player); }
    private static final Map<Identifier, Advancement> ALL = new HashMap<>();

    public final Identifier id;
    /** What @mod.advancement runs when a player earns it. */
    public Earned on_earned;

    private Advancement(Identifier id) { this.id = id; }
    public static Advancement of(String name) { return ALL.computeIfAbsent(Mods.id(name), Advancement::new); }

    /** Gives it to the player, whatever else it takes. */
    public void give(Player player) {
        if (!(player instanceof ServerPlayer p)) return;
        var a = holder(p);
        for (var c : list(p.getAdvancements().getOrStartProgress(a).getRemainingCriteria())) p.getAdvancements().award(a, c);
    }
    /** Takes it back, so that it can be earned again. */
    public void take(Player player) {
        if (!(player instanceof ServerPlayer p)) return;
        var a = holder(p);
        for (var c : list(p.getAdvancements().getOrStartProgress(a).getCompletedCriteria())) p.getAdvancements().revoke(a, c);
    }
    /** True if the player has earned it. */
    public boolean has(Player player) {
        return player instanceof ServerPlayer p && p.getAdvancements().getOrStartProgress(holder(p)).isDone();
    }

    private static List<String> list(Iterable<String> names) {
        var out = new ArrayList<String>();
        names.forEach(out::add);
        return out;
    }
    private AdvancementHolder holder(ServerPlayer p) {
        var a = p.level().getServer().getAdvancements().get(id);
        if (a == null) throw new IllegalStateException("there is no advancement " + id);
        return a;
    }
    public static void earned(AdvancementHolder holder, ServerPlayer player) {
        var a = ALL.get(holder.id());
        if (a != null && a.on_earned != null) a.on_earned.call(player);
    }
}
