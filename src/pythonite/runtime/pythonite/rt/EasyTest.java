package pythonite.rt;

import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.*;
import net.minecraft.world.level.GameType;

/** Helpers for @mod.test functions. */
public final class EasyTest {
    /** A real server player standing in the test area. */
    public static ServerPlayer player(GameTestHelper t) {
        var p = t.makeMockServerPlayerInLevel();
        p.setGameMode(GameType.SURVIVAL);
        var c = net.minecraft.world.phys.Vec3.atBottomCenterOf(t.absolutePos(new BlockPos(1, 2, 1)));
        p.snapTo(c.x(), c.y(), c.z());
        return p;
    }
    /** The world the test runs in. */
    public static ServerLevel get_world(GameTestHelper t) { return t.getLevel(); }
    /** Turns a position inside the test area into a world position. */
    public static BlockPos at(GameTestHelper t, int x, int y, int z) { return t.absolutePos(new BlockPos(x, y, z)); }
    /** Right-clicks with an item, the way a player would. */
    public static void use_item(GameTestHelper t, ServerPlayer player, net.minecraft.world.level.ItemLike item) {
        var s = new net.minecraft.world.item.ItemStack(item);
        player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, s);
        player.gameMode.useItem(player, t.getLevel(), s, net.minecraft.world.InteractionHand.MAIN_HAND);
    }
    /** Runs one @mod.test: a failed assert or any error fails the test with its message. */
    public static void run_test(GameTestHelper t, boolean finish, Fn.F0<Task<?>> body) {
        Task<?> task;
        try { task = body.call(); }
        catch (net.minecraft.gametest.framework.GameTestException e) { throw e; }
        catch (Throwable e) { Py.LOG.error("Test failed", e); t.fail(message(e)); return; }
        if (task == null) { if (finish) t.succeed(); return; }
        t.succeedWhen(() -> {
            if (!task.done() && Task.OUTSIDE.get() > 0) try { Thread.sleep(50); } catch (InterruptedException e) { } // tests run faster than real time; other processes do not
            if (!task.done()) throw t.assertionException(net.minecraft.network.chat.Component.literal("the test did not finish in time"));
            if (task.future.isCompletedExceptionally()) t.fail(message(task.future.exceptionNow()));
        });
    }
    private static String message(Throwable e) { return e.getMessage() == null ? e.toString() : e.getMessage(); }
}
