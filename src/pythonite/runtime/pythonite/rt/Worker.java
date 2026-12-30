package pythonite.rt;

import com.google.gson.*;
import java.io.*;
import java.lang.reflect.Type;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.fabricmc.loader.api.FabricLoader;

/**
 * @python functions: runs them in a real Python process next to the game, and talks to it over
 * stdin and stdout, one JSON message per line. The process starts on the first call.
 */
public final class Worker {
    private static final Gson GSON = new GsonBuilder().serializeSpecialFloatingPointValues().create();
    private static Worker instance;
    private final Map<Integer, CompletableFuture<JsonElement>> waiting = new ConcurrentHashMap<>();
    private final ExecutorService writer = Executors.newSingleThreadExecutor(Thread.ofPlatform().daemon().name("pythonite-python").factory());
    private Process process; private BufferedWriter out; private int next;

    public static <T> Task<T> call(String fn, Type type, Object... args) {
        synchronized (Worker.class) { if (instance == null) instance = new Worker(); }
        var t = new Task<T>(null);
        Task.outside(t);
        instance.send(fn, args).whenComplete((r, e) -> {
            if (e != null) t.future.completeExceptionally(e);
            else try { t.future.complete(GSON.fromJson(r, type)); } catch (RuntimeException x) { t.future.completeExceptionally(new IllegalStateException(fn + "() returned " + r + ", which does not match its return type", x)); }
        });
        return t;
    }
    private CompletableFuture<JsonElement> send(String fn, Object[] args) {
        var f = new CompletableFuture<JsonElement>();
        var body = GSON.toJsonTree(args); // copied now, on the game thread, so later changes don't race
        writer.execute(() -> {
            int id = 0;
            try {
                if (process == null || !process.isAlive()) start();
                id = ++next; waiting.put(id, f);
                var o = new JsonObject(); o.addProperty("id", id); o.addProperty("fn", fn); o.add("args", body);
                out.write(GSON.toJson(o)); out.write("\n"); out.flush();
            } catch (Exception e) { waiting.remove(id); f.completeExceptionally(e); }
        });
        return f;
    }

    private static String resource(String n) throws IOException {
        try (var in = Worker.class.getResourceAsStream("/pythonite-python/" + Mods.MOD + "/" + n)) { return new String(in.readAllBytes(), StandardCharsets.UTF_8); }
    }
    private static boolean works(List<String> cmd) {
        try {
            var c = new ArrayList<>(cmd); c.addAll(List.of("-c", "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)"));
            var p = new ProcessBuilder(c).redirectErrorStream(true).start(); p.getInputStream().readAllBytes();
            return p.waitFor() == 0;
        } catch (IOException | InterruptedException e) { return false; }
    }
    private static List<String> findPython() {
        String env = System.getenv("PYTHONITE_PYTHON");
        if (env != null) return List.of(env);
        for (var c : List.of(List.of("python3"), List.of("py", "-3"), List.of("python"))) if (works(c)) return c;
        throw new IllegalStateException("This mod needs Python 3.9 or newer. Install it from python.org, or set PYTHONITE_PYTHON to its path.");
    }
    private void start() throws Exception {
        Path dir = FabricLoader.getInstance().getGameDir().resolve("pythonite").resolve(Mods.MOD);
        Files.createDirectories(dir);
        String req = resource("requirements.txt").strip();
        var names = new ArrayList<>(List.of("worker.py", "functions.py"));
        for (String n : resource("files.txt").split("\n")) if (!n.isBlank()) names.add(n.strip());
        for (String n : names) Files.writeString(dir.resolve(n), resource(n));
        List<String> py = findPython();
        if (!req.isEmpty()) {
            Path env = Path.of(System.getProperty("pythonite.envs", dir.toString())).resolve("env-" + Integer.toHexString((req + py).hashCode())), done = env.resolve("ready");
            Path exe = env.resolve(System.getProperty("os.name").startsWith("Windows") ? "Scripts/python.exe" : "bin/python");
            if (!Files.exists(done)) {
                Py.LOG.info("Installing Python packages for {}: {}. This happens once.", Mods.MOD, req.replace("\n", ", "));
                Files.writeString(dir.resolve("requirements.txt"), req);
                var v = new ArrayList<>(py); v.addAll(List.of("-m", "venv", env.toString())); run(v);
                run(List.of(exe.toString(), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", dir.resolve("requirements.txt").toString()));
                Files.writeString(done, "ok");
            }
            py = List.of(exe.toString());
        }
        var c = new ArrayList<>(py); c.addAll(List.of("-u", dir.resolve("worker.py").toString()));
        var p = new ProcessBuilder(c).directory(dir.toFile()).redirectError(ProcessBuilder.Redirect.PIPE);
        p.environment().put("PYTHONIOENCODING", "utf-8");
        process = p.start();
        out = process.outputWriter(StandardCharsets.UTF_8);
        var me = process;
        Runtime.getRuntime().addShutdownHook(new Thread(me::destroy));
        Thread.ofPlatform().daemon().name("pythonite-python-log").start(() -> { try (var r = me.errorReader(StandardCharsets.UTF_8)) { r.lines().forEach(l -> Py.LOG.info("[python] {}", l)); } catch (Exception e) { } });
        Thread.ofPlatform().daemon().name("pythonite-python-read").start(() -> {
            try (var r = me.inputReader(StandardCharsets.UTF_8)) {
                for (String l; (l = r.readLine()) != null; ) {
                    var o = JsonParser.parseString(l).getAsJsonObject();
                    var f = waiting.remove(o.get("id").getAsInt());
                    if (f == null) continue;
                    if (o.has("error")) f.completeExceptionally(new RuntimeException("Python error:\n" + o.get("error").getAsString()));
                    else f.complete(o.get("result"));
                }
            } catch (Exception e) { Py.LOG.error("Lost the connection to Python", e); }
            for (int k : List.copyOf(waiting.keySet())) { var f = waiting.remove(k); if (f != null) f.completeExceptionally(new IllegalStateException("The Python process stopped")); }
        });
    }
    private static void run(List<String> c) throws Exception {
        var p = new ProcessBuilder(c).redirectErrorStream(true).start();
        String o = new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        if (p.waitFor() != 0) throw new IllegalStateException(String.join(" ", c) + " failed:\n" + o);
    }
}
