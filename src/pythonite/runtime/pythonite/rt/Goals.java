package pythonite.rt;

import java.util.EnumSet;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.goal.Goal;
import net.minecraft.world.entity.ai.goal.GoalSelector;

/** A @mod.goal method. A def runs once each time it starts; an async def goes on until it returns, and is dropped if something more important takes over. */
public final class Goals extends Goal {
    private final Mob mob;
    private final int cooldown;
    private final BooleanSupplier when;
    private final Supplier<Task<?>> run;
    private Task<?> task;
    private int ready;

    private Goals(Mob mob, double cooldown, boolean moves, BooleanSupplier when, Supplier<Task<?>> run) {
        this.mob = mob;
        this.cooldown = (int) Math.round(cooldown * 20);
        this.when = when;
        this.run = run;
        if (moves) setFlags(EnumSet.of(Goal.Flag.MOVE, Goal.Flag.LOOK));
    }
    /** Called by generated code for each new creature. */
    public static void add(Mob mob, GoalSelector selector, int priority, double cooldown, boolean moves, BooleanSupplier when, Supplier<Task<?>> run) {
        selector.addGoal(priority, new Goals(mob, cooldown, moves, when, run));
    }
    @Override public boolean canUse() {
        if (mob.tickCount < ready) return false;
        try { return when == null || when.getAsBoolean(); } catch (Throwable t) { failed(t); return false; }
    }
    @Override public boolean canContinueToUse() { return task != null && !task.done(); }
    @Override public void start() {
        try {
            task = run.get();
            if (task != null) task.over = mob::isDeadOrDying;
        } catch (Throwable t) { failed(t); }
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
