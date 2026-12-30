package pythonite.rt;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.effect.*;
import net.minecraft.world.entity.LivingEntity;

/** The effect behind @mod.effect. */
public class EasyEffect extends MobEffect {
    public interface Tick { void call(LivingEntity entity, ServerLevel world, int level); }
    public Tick on_tick; private final int every;
    public EasyEffect(MobEffectCategory c, int color, int every) { super(c, color); this.every = Math.max(1, every); }
    @Override public boolean applyEffectTick(ServerLevel l, LivingEntity e, int amp) { if (on_tick != null) on_tick.call(e, l, amp + 1); return true; }
    @Override public boolean shouldApplyEffectTickThisTick(int t, int amp) { return t % every == 0; }
}
