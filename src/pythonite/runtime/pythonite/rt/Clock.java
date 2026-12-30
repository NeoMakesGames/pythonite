package pythonite.rt;

import java.util.*;
import net.fabricmc.fabric.api.event.lifecycle.v1.*;
import net.minecraft.server.MinecraftServer;

/** Runs things later on the server thread or the client thread. */
public class Clock {
    record Job(long at, long seq, Runnable run) {}
    protected final PriorityQueue<Job> jobs = new PriorityQueue<>(Comparator.comparingLong(Job::at).thenComparingLong(Job::seq));
    protected long now, seq;

    static final class Server extends Clock {
        MinecraftServer server;
        @Override void execute(Runnable r) { var s = server; if (s != null) s.execute(r); }
        @Override boolean mine() { return server != null && server.isSameThread(); }
    }
    static final Server SERVER = new Server();
    static Clock client;

    /** Called once when the mod starts. */
    public static void init() {
        ServerLifecycleEvents.SERVER_STARTING.register(s -> { SERVER.server = s; SERVER.jobs.clear(); SERVER.now = 0; });
        ServerLifecycleEvents.SERVER_STOPPED.register(s -> { SERVER.server = null; SERVER.jobs.clear(); });
        ServerTickEvents.END_SERVER_TICK.register(s -> SERVER.tick());
    }
    public static MinecraftServer server() { return SERVER.server; }

    void execute(Runnable r) { throw new IllegalStateException(); }
    boolean mine() { return false; }

    static Clock current() {
        if (SERVER.mine()) return SERVER;
        if (client != null && client.mine()) return client;
        throw new IllegalStateException("sleep(), after() and await only work on a game thread, while a world is running");
    }
    void after(long ticks, Runnable r) { jobs.add(new Job(now + Math.max(1, ticks), seq++, r)); }
    void tick() {
        now++;
        while (!jobs.isEmpty() && jobs.peek().at <= now) {
            Job j = jobs.poll();
            try { j.run.run(); } catch (Throwable t) { Py.LOG.error("A delayed action failed", t); }
        }
    }
    /** after(seconds, action) */
    public static void later(double seconds, Runnable r) { current().after(Math.round(seconds * 20), r); }
    /** Server timers made with @mod.every. */
    public static void every(int ticks, java.util.function.Consumer<MinecraftServer> r) {
        int n = Math.max(1, ticks);
        ServerTickEvents.END_SERVER_TICK.register(s -> { if (s.getTickCount() % n == 0) r.accept(s); });
    }
}
