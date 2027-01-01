package pythonite.rt;

import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;
import net.minecraft.world.entity.Entity;

/**
 * The result of an async function. Everything after an await runs on the game thread that
 * started the function, and is dropped if the player or entity it was started for is gone.
 */
public final class Task<T> {
    /** Work going on outside the game's own thread. */
    static final java.util.concurrent.atomic.AtomicInteger OUTSIDE = new java.util.concurrent.atomic.AtomicInteger();
    public final CompletableFuture<T> future = new CompletableFuture<>();
    private final Entity owner;
    private boolean waitedOn;
    /** A second reason to drop it, besides a removed owner. */
    java.util.function.BooleanSupplier over;

    public Task(Entity owner) { this.owner = owner; }

    public void finish(T value) { future.complete(value); }
    public void fail(Throwable t) {
        future.completeExceptionally(t);
        if (!waitedOn) Py.LOG.error("An async function failed", t);
    }
    public boolean done() { return future.isDone(); }
    public void cancel() { future.cancel(false); }
    private boolean gone() { return future.isDone() || owner != null && owner.isRemoved() || over != null && over.getAsBoolean(); }

    /** Runs a step; errors end the task. */
    public void step(Fn.A0 body) {
        if (gone()) { future.cancel(false); return; }
        try { body.call(); } catch (Throwable t) { fail(t); }
    }
    public <R> void await(CompletableFuture<R> f, Consumer<R> then) {
        Clock clock = Clock.current();
        f.whenComplete((r, err) -> clock.execute(() -> {
            if (err instanceof java.util.concurrent.CancellationException) { future.cancel(false); return; }
            if (err != null) { if (!gone()) fail(err instanceof java.util.concurrent.CompletionException && err.getCause() != null ? err.getCause() : err); return; }
            step(() -> then.accept(r));
        }));
    }
    public <R> void await(Task<R> t, Consumer<R> then) { t.waitedOn = true; await(t.future, then); }

    /** A loop whose body contains await. Written so that long loops do not grow the stack. */
    public static final class Loop {
        private boolean running, again;
        public Fn.A0 body;
        public void next() {
            if (running) { again = true; return; }
            running = true;
            try { do { again = false; body.call(); } while (again); } finally { running = false; }
        }
    }

    static void outside(Task<?> t) { OUTSIDE.incrementAndGet(); t.future.whenComplete((r, e) -> OUTSIDE.decrementAndGet()); }
    public static Task<Void> sleep(double seconds) { return ticks((int) Math.max(1, Math.round(seconds * 20))); }
    public static Task<Void> ticks(int n) {
        var t = new Task<Void>(null);
        Clock.current().after(n, () -> t.finish(null));
        return t;
    }
    /** Runs work off the game thread. The work must not touch the game. */
    public static <T> Task<T> background(Fn.F0<T> work) {
        var t = new Task<T>(null);
        t.waitedOn = true;
        outside(t);
        Thread.ofVirtual().name("pythonite-background").start(() -> { try { t.finish(work.call()); } catch (Throwable e) { t.fail(e); } });
        return t;
    }
}
