package pythonite.rt;

import com.mojang.brigadier.arguments.*;
import com.mojang.brigadier.builder.*;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.util.*;
import java.util.function.Function;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.minecraft.commands.*;
import net.minecraft.server.permissions.PermissionCheck;

/** @mod.command: builds a Brigadier command from a function's parameters. */
public final class Cmd {
    public record Arg(String name, Function<CommandBuildContext, ArgumentType<?>> type, boolean optional) {}
    public interface Body { void run(Args a) throws CommandSyntaxException; }
    public static final class Args {
        public final CommandContext<CommandSourceStack> ctx; public final CommandSourceStack source; private final Set<String> given;
        Args(CommandContext<CommandSourceStack> c, Set<String> g) { ctx = c; source = c.getSource(); given = g; }
        public boolean has(String n) { return given.contains(n); }
    }
    static PermissionCheck level(String s) {
        return switch (s) { case "everyone" -> Commands.LEVEL_ALL; case "moderator" -> Commands.LEVEL_MODERATORS; case "op" -> Commands.LEVEL_GAMEMASTERS; case "admin" -> Commands.LEVEL_ADMINS; default -> Commands.LEVEL_OWNERS; };
    }
    public static void register(String path, String permission, Body body, Arg... args) {
        CommandRegistrationCallback.EVENT.register((d, reg, env) -> {
            ArgumentBuilder<CommandSourceStack, ?> chain = null;
            for (int i = args.length; i >= 0; i--) {
                final int n = i;
                ArgumentBuilder<CommandSourceStack, ?> b = i == 0 ? null : Commands.argument(args[i - 1].name, args[i - 1].type.apply(reg));
                String[] words = path.split(" ");
                if (i == 0) b = Commands.literal(words[words.length - 1]);
                if (n == args.length || args[n].optional) {
                    var given = new HashSet<String>(); for (int k = 0; k < n; k++) given.add(args[k].name);
                    b.executes(c -> { body.run(new Args(c, given)); return 1; });
                }
                if (chain != null) b.then(chain);
                if (i == 0) {
                    for (int w = words.length - 2; w >= 0; w--) { var o = Commands.literal(words[w]); o.then(b); b = o; }
                    if (!permission.equals("everyone")) ((LiteralArgumentBuilder<CommandSourceStack>) b).requires(Commands.hasPermission(level(permission)));
                    d.register((LiteralArgumentBuilder<CommandSourceStack>) b);
                }
                chain = b;
            }
        });
    }
}
