package pythonite.reload;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;

/** Waits for `pythonite run` to leave a request in the reload folder, does it, and writes back how it went. */
public final class Reload implements ModInitializer {
    static final Path FOLDER = Path.of(System.getProperty("pythonite.reload", "reload"));
    /** set by the client side, in the player's own game */
    static Runnable assets, quit;
    private static int ticks;

    @Override
    public void onInitialize() {
        ServerTickEvents.END_SERVER_TICK.register(server -> {
            if (server.isDedicatedServer()) poll(server);
        });
    }

    static void poll(MinecraftServer server) {
        if (++ticks % 5 != 0) return;
        Path request = FOLDER.resolve("request.txt");
        if (!Files.exists(request)) return;
        var asked = new Properties();
        try (var in = Files.newBufferedReader(request)) {
            asked.load(in);
            Files.delete(request);
        } catch (IOException e) {
            return;
        }
        String round = asked.getProperty("round"), answer = "ok";
        try {
            if (asked.containsKey("quit")) {
                if (quit != null) quit.run();
                else server.halt(false);
            }
            if (asked.containsKey("classes")) {
                Swap.swap(Path.of(asked.getProperty("started")), Path.of(asked.getProperty("classes")), Files.readAllLines(Path.of(asked.getProperty("names"))), Integer.parseInt(round));
            }
            if (asked.containsKey("assets") && assets != null) assets.run();
            if (asked.containsKey("data") && server != null) {
                server.reloadResources(server.getPackRepository().getSelectedIds()).exceptionally(e -> {
                    say(server, "§cMinecraft could not load the new data, see the log");
                    return null;
                });
            }
        } catch (Swap.Restart e) {
            answer = "restart\n" + e.getMessage();
        } catch (Throwable e) {
            e.printStackTrace();
            answer = "error\n" + e;
        }
        String chat = asked.getProperty(answer.equals("ok") ? "chat" : "chat_failed");
        if (chat != null && server != null) say(server, chat);
        try {
            Path part = FOLDER.resolve("result.tmp");
            Files.writeString(part, answer, StandardCharsets.UTF_8);
            Files.move(part, FOLDER.resolve("result-" + round + ".txt"), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            e.printStackTrace();
        }
    }

    private static void say(MinecraftServer server, String text) {
        server.getPlayerList().broadcastSystemMessage(Component.literal(text), false);
    }
}
