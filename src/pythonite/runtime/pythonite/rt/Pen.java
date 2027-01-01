package pythonite.rt;

import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.world.item.ItemStack;

/** Draws in the world: def draw(self, pen). It is used for each picture on the screen, so everything moves smoothly.
 *  Sizes are in blocks, angles in degrees, colors are 0xRRGGBB, and light goes from 0 (invisible) to 1. */
public abstract class Pen {
    /** A class with def draw(self, pen). */
    public interface Drawn { void draw(Pen pen); }

    /** Ticks, with decimals between two ticks. For an entity since it appears in the game, for a block the world's game time. */
    public double age;

    /** A pen that is somewhere else. This one stays where it is. */
    public abstract Pen move(@Opt("0.0") double x, @Opt("0.0") double y, @Opt("0.0") double z);
    /** A pen that is turned. What it draws, and where it moves, turns with it. */
    public abstract Pen turn(@Opt("0.0") double x, @Opt("0.0") double y, @Opt("0.0") double z);
    /** A pen that always faces the player, for flat things such as items. */
    public abstract Pen facing();
    /** A pen that draws bigger or smaller. */
    public abstract Pen scale(double size);
    /** A shining picture that lies flat. */
    public abstract void flat(String picture, double size, @Opt("0.0") double spin, @Opt("0xFFFFFF") int color, @Opt("1.0") double light);
    /** A shining picture around a circle, like a crown. */
    public abstract void band(String picture, double size, double height, @Opt("0.0") double spin, @Opt("0xFFFFFF") int color, @Opt("1.0") double light, @Opt("2") int times);
    /** A beam of light that goes up. */
    public abstract void beam(double height, double size, @Opt("0xFFFFFF") int color, @Opt("1.0") double light);
    /** A soft ball of light. */
    public abstract void glow(double size, @Opt("0xFFFFFF") int color, @Opt("1.0") double light);
    /** Flames that go up. */
    public abstract void fire(double size, double height, @Opt("0xFF6A1A") int color, @Opt("1.0") double light);
    /** The model of an item or block. */
    public abstract void item(ItemStack item, @Opt("1.0") double size, @Opt("false") boolean bright);
    /** A model from Blockbench, with one of its animations. */
    public abstract void model(String name, @Opt("\"\"") String animation, @Opt("-1.0") double time, @Opt("1.0") double size, @Opt("false") boolean bright, @Opt("0xFFFFFF") int color);
    /** Shows particles where the pen is, in each tick. */
    public abstract void particles(ParticleOptions particle, @Opt("1") int count, @Opt("0.5") double spread, @Opt("0.0") double speed);
    /** Shakes the view of players who are near. */
    public abstract void shake(double power);
    /** Colors the whole screen of players who are near. */
    public abstract void flash(@Opt("0xFFFFFF") int color, @Opt("1.0") double light);
}
