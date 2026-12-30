package helper;
import net.minecraft.world.entity.Entity;
public class Speed { public static double of(Entity e, java.util.function.Function<Double, Double> f) { return f.apply(e.getDeltaMovement().length()); } }
