package pythonite.rt;

import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.projectile.ThrowableProjectile;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.*;

/** What a class gets that extends Projectile and has @mod.entity(): it flies, falls a little, and is gone when it hits something. */
public class EasyProjectile extends ThrowableProjectile implements Pen.Drawn {
    public EasyProjectile(EntityType<? extends EasyProjectile> type, Level level) { super(type, level); }
    /** Write this in your own projectile to draw it: def draw(self, pen). */
    @Override public void draw(Pen pen) {}
    @Override protected void defineSynchedData(SynchedEntityData.Builder b) {}
    @Override protected void onHit(HitResult hit) { super.onHit(hit); if (!level().isClientSide()) discard(); }
    @Override public boolean shouldRenderAtSqrDistance(double d) { return d < 128 * 128; }
}
