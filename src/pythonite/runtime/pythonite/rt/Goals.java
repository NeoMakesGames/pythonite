package pythonite.rt;

import com.mojang.serialization.Codec;
import java.util.*;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerEntityEvents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.goal.Goal;
import net.minecraft.world.entity.ai.goal.GoalSelector;

/** A @mod.goal. A def runs once each time it starts; an async def goes on until it returns, and is dropped if something more important takes over. */
public final class Goals extends Goal {
    /** A goal on its own: what @mod.goal above a function makes. */
    public static final class Kind {
        private static final Map<String, Kind> ALL = new LinkedHashMap<>();
        /** The ones that a creature was given with give(), saved with it: "mod:name priority". */
        private static AttachmentType<List<String>> given;
        private final String id;
        private final int priority;
        private final double cooldown;
        private final boolean moves;
        private final Class<? extends Mob> wants;
        /** Makes it for a creature, with the defaults of its parameters; null if one has no default. */
        private final Function<Mob, Goals> own;
        private final Set<String> mobs;

        public Kind(String id, int priority, double cooldown, boolean moves, Class<? extends Mob> wants, Function<Mob, Goals> own, String... mobs) {
            this.id = id;
            this.priority = priority;
            this.cooldown = cooldown;
            this.moves = moves;
            this.wants = wants;
            this.own = own;
            this.mobs = Set.of(mobs);
            if (given == null) listen();
            ALL.put(id, this);
        }
        /** What shout(self) gives for a def: a Goal like Minecraft's own. */
        public Goals make_once(Mob mob, BooleanSupplier when, Runnable run) { return make(mob, when, () -> { run.run(); return null; }); }
        /** The same for an async def. */
        public Goals make_ongoing(Mob mob, BooleanSupplier when, Supplier<Object> run) { return make(mob, when, () -> (Task<?>) run.get()); }
        private Goals make(Mob mob, BooleanSupplier when, Supplier<Task<?>> run) {
            var goal = new Goals(mob, cooldown, moves, when, run);
            goal.kind = this;
            return goal;
        }
        private static void listen() {
            given = AttachmentRegistry.create(Mods.id("goals"), b -> b.persistent(Codec.STRING.listOf()));
            ServerEntityEvents.ENTITY_LOAD.register((e, level) -> {
                if (!(e instanceof Mob mob)) return;
                var type = BuiltInRegistries.ENTITY_TYPE.getKey(mob.getType()).toString();
                for (var k : ALL.values()) if (k.mobs.contains(type) && k.wants.isInstance(mob)) k.add(mob, selector(mob), k.priority);
                for (var line : mob.getAttachedOrElse(given, List.of())) {
                    var p = line.split(" ");
                    var k = ALL.get(p[0]);
                    if (k != null && k.wants.isInstance(mob)) k.add(mob, selector(mob), Integer.parseInt(p[1]));
                }
            });
        }
        /** Gives this goal to one creature, which keeps it. */
        public void give(Mob mob) { give(mob, priority); }
        public void give(Mob mob, int priority) {
            if (own == null) throw new IllegalArgumentException("the goal " + id + " needs values: use add_goal in register_goals");
            if (!wants.isInstance(mob)) throw new IllegalArgumentException("the goal " + id + " is for a " + wants.getSimpleName() + ", not for " + mob.getName().getString());
            if (mob.level().isClientSide()) return;
            var list = others(mob);
            list.add(id + " " + priority);
            mob.setAttached(given, List.copyOf(list));
            later(() -> add(mob, selector(mob), priority));
        }
        public void take(Mob mob) {
            if (mob.level().isClientSide()) return;
            mob.setAttached(given, List.copyOf(others(mob)));
            later(() -> remove(selector(mob)));
        }
        private List<String> others(Mob mob) {
            var list = new ArrayList<>(mob.getAttachedOrElse(given, List.of()));
            list.removeIf(x -> x.startsWith(id + " "));
            return list;
        }
        private void add(Mob mob, GoalSelector selector, int priority) {
            if (own == null) return;
            remove(selector);
            selector.addGoal(priority, own.apply(mob));
        }
        private void remove(GoalSelector selector) { selector.removeAllGoals(g -> g instanceof Goals x && x.kind == this); }
    }

    /** More than 0 while a goal's own code runs, when the list of goals must not change. */
    private static int busy;

    private final Mob mob;
    private final int cooldown;
    private final BooleanSupplier when;
    private final Supplier<Task<?>> run;
    private Kind kind;
    private Task<?> task;
    private int ready;

    private Goals(Mob mob, double cooldown, boolean moves, BooleanSupplier when, Supplier<Task<?>> run) {
        this.mob = mob;
        this.cooldown = (int) Math.round(cooldown * 20);
        this.when = when;
        this.run = run;
        if (moves) setFlags(EnumSet.of(Goal.Flag.MOVE, Goal.Flag.LOOK));
    }
    /** Called by generated code for each new creature with @mod.goal methods. */
    public static void add(Mob mob, GoalSelector selector, int priority, double cooldown, boolean moves, BooleanSupplier when, Supplier<Task<?>> run) {
        selector.addGoal(priority, new Goals(mob, cooldown, moves, when, run));
    }
    /** Called by generated code for each new creature with your own goals in goals=. */
    public static void give(Mob mob, GoalSelector selector, Kind kind) { kind.add(mob, selector, kind.priority); }

    /** Mob has no public way to its goals in every version; the game's names are the real ones, so this finds it. */
    private static GoalSelector selector(Mob mob) {
        try {
            var f = Mob.class.getDeclaredField("goalSelector");
            f.setAccessible(true);
            return (GoalSelector) f.get(mob);
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
    }
    private static void later(Runnable r) {
        if (busy == 0) r.run();
        else Clock.later(0, r);
    }
    @Override public boolean canUse() {
        if (mob.tickCount < ready) return false;
        busy++;
        try { return when == null || when.getAsBoolean(); } catch (Throwable t) { failed(t); return false; } finally { busy--; }
    }
    @Override public boolean canContinueToUse() { return task != null && !task.done(); }
    @Override public void start() {
        busy++;
        try {
            task = run.get();
            if (task != null) task.over = mob::isDeadOrDying;
        } catch (Throwable t) { failed(t); } finally { busy--; }
    }
    @Override public void stop() {
        if (task != null) task.cancel();
        task = null;
        ready = Math.max(ready, mob.tickCount + cooldown);
    }
    /** An error must not stop the game, or fill the log twenty times a second. */
    private void failed(Throwable t) {
        ready = mob.tickCount + 100;
        Py.LOG.error("A goal of " + mob.getName().getString() + " failed", t);
    }
}
