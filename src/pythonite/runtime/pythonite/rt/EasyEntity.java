package pythonite.rt;

import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.*;

/** What a class gets that extends Entity and has @mod.entity(): something in the world that is not a creature. */
public class EasyEntity extends Entity {
    int drawn = -1;        // the last tick in which the pen made particles
    public EasyEntity(EntityType<?> type, Level level) { super(type, level); }
    /** Write this in your own entity to draw it: def draw(self, pen). */
    public void draw(Pen pen) {}
    @Override protected void defineSynchedData(SynchedEntityData.Builder b) {}
    @Override protected void readAdditionalSaveData(ValueInput in) {}
    @Override protected void addAdditionalSaveData(ValueOutput out) {}
    @Override public boolean hurtServer(ServerLevel l, DamageSource s, float amount) { return false; }
    @Override public boolean shouldRenderAtSqrDistance(double d) { return d < 160 * 160; }
}
