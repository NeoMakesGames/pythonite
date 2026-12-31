package pythonite.rt;

import com.mojang.blaze3d.vertex.*;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.entity.*;
import net.minecraft.client.renderer.entity.state.EntityRenderState;
import net.minecraft.client.renderer.item.*;
import net.minecraft.client.renderer.rendertype.*;
import net.minecraft.client.renderer.state.level.CameraRenderState;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.*;
import org.joml.*;

/** Draws the entities that have def draw(self, pen). */
public class PenRenderer extends EntityRenderer<EasyEntity, PenRenderer.State> {
    static final int BRIGHT = 0xF000F0;
    static final Identifier WHITE = Mods.id("textures/pythonite/white.png");
    static double shake, flash; static int flashColor;

    public static class State extends EntityRenderState { EasyEntity entity; double age; boolean fresh; Vector3f base; }

    final ItemModelResolver items;
    public PenRenderer(EntityRendererProvider.Context c) { super(c); items = c.getItemModelResolver(); }
    @Override public State createRenderState() { return new State(); }
    @Override protected boolean affectedByCulling(EasyEntity e) { return false; }      // what it draws can be far away from it
    @Override public void extractRenderState(EasyEntity e, State s, float part) { super.extractRenderState(e, s, part); s.entity = e; s.age = e.tickCount + part; }
    @Override public void submit(State s, PoseStack pose, SubmitNodeCollector out, CameraRenderState camera) {
        super.submit(s, pose, out, camera);
        s.fresh = s.entity.drawn != s.entity.tickCount && !Minecraft.getInstance().isPaused(); s.entity.drawn = s.entity.tickCount; s.base = pose.last().pose().getTranslation(new Vector3f());
        var p = new Client(this, s, new Matrix4f(pose.last().pose()), out, camera); p.age = s.age; s.entity.draw(p);
    }

    /** Called once for each mod. */
    static void init() {
        net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents.END_CLIENT_TICK.register(m -> {
            if (m.player == null || shake <= 0.01) return;
            float a = (float) ((m.player.tickCount % 2 == 0 ? 1 : -1) * shake); shake = 0;
            m.player.setXRot(m.player.getXRot() + a * 0.6f); m.player.setYRot(m.player.getYRot() + a * (0.6f + (float) java.lang.Math.random() * 0.4f));
        });
        EasyClient.hud("pythonite_flash", (g, p) -> { if (flash > 0.01) g.fill(0, 0, g.guiWidth(), g.guiHeight(), (int) (java.lang.Math.min(flash, 1) * 255) << 24 | flashColor & 0xFFFFFF); flash = 0; });
    }

    static final class Client extends Pen {
        final PenRenderer r; final State s; final Matrix4f m; final SubmitNodeCollector out; final CameraRenderState camera;
        Client(PenRenderer r, State s, Matrix4f m, SubmitNodeCollector out, CameraRenderState camera) { this.r = r; this.s = s; this.m = m; this.out = out; this.camera = camera; }
        private Pen with(Consumer<Matrix4f> f) { var n = new Matrix4f(m); f.accept(n); var p = new Client(r, s, n, out, camera); p.age = age; return p; }
        @Override public Pen move(double x, double y, double z) { return with(n -> n.translate((float) x, (float) y, (float) z)); }
        @Override public Pen turn(double x, double y, double z) { return with(n -> n.rotateY(rad(y)).rotateX(rad(x)).rotateZ(rad(z))); }
        @Override public Pen scale(double size) { return with(n -> n.scale((float) size)); }
        private static float rad(double degrees) { return (float) java.lang.Math.toRadians(degrees); }

        @Override public void flat(String picture, double size, double spin, int color, double light) {
            if (size <= 0) return;
            float z = (float) size;
            picture(((Client) turn(0, spin, 0)).m, picture, color, light, q -> q.face(-z, 0, -z, 0, 0, 1, -z, 0, z, 0, 1, 1, z, 0, z, 1, 1, 1, z, 0, -z, 1, 0, 1));
        }
        @Override public void band(String picture, double size, double height, double spin, int color, double light, int times) {
            int n = 32; float h = (float) height;
            picture(((Client) turn(0, spin, 0)).m, picture, color, light, q -> { for (int i = 0; i < n; i++) {
                double a = java.lang.Math.PI * 2 * i / n, b = java.lang.Math.PI * 2 * (i + 1) / n; float u = (float) times * i / n, v = (float) times * (i + 1) / n;
                float ax = (float) (java.lang.Math.cos(a) * size), az = (float) (java.lang.Math.sin(a) * size), bx = (float) (java.lang.Math.cos(b) * size), bz = (float) (java.lang.Math.sin(b) * size);
                q.face(ax, 0, az, u, 1, 1, bx, 0, bz, v, 1, 1, bx, h, bz, v, 0, 1, ax, h, az, u, 0, 1);
            } });
        }
        @Override public void fire(double size, double height, int color, double light) {
            // the game's own fire: 32 small pictures below each other. The outer flames get your color, the inner ones stay yellow.
            for (int layer = 0; layer < 2; layer++) {
                float big = layer == 0 ? 1 : 0.65f, frame = ((int) (age * 1.5) + layer * 13) % 32 / 32f, end = frame + 1 / 32f;
                float w = (float) size * big, h = (float) height * big;
                picture(m, "minecraft:block/fire_0", layer == 0 ? color : 0xFFE08A, light, q -> { for (int i = 0; i < 4; i++) {
                    double a = java.lang.Math.PI * i / 4 + age * 0.05; float x = (float) java.lang.Math.cos(a) * w, z = (float) java.lang.Math.sin(a) * w;
                    q.face(-x, 0, -z, 0, end, 1, x, 0, z, 1, end, 1, x * 0.35f, h, z * 0.35f, 1, frame, 0.4f, -x * 0.35f, h, -z * 0.35f, 0, frame, 0.4f);
                } });
                light(m, color, light * 0.45, q -> q.cone(w * 0.9f, w * 0.1f, h, 1, 0));
            }
        }
        @Override public void beam(double height, double size, int color, double light) {
            light(m, color, light * 0.5, q -> { for (float k : new float[]{1, 0.6f, 0.3f}) q.cone((float) size * k, (float) size * k, (float) height, 0.8f, 0.35f); });
        }
        @Override public void glow(double size, int color, double light) {
            if (size <= 0) return;
            var at = m.getTranslation(new Vector3f()); float z = (float) size * m.getScale(new Vector3f()).x;
            light(new Matrix4f().translation(at).rotate(camera.orientation), color, light, q -> q.disc(z));
        }
        @Override public void item(ItemStack item, double size, boolean bright) {
            if (size <= 0) return;
            var state = new ItemStackRenderState(); r.items.updateForTopItem(state, item, ItemDisplayContext.FIXED, s.entity.level(), null, 0);
            var p = new PoseStack(); p.mulPose(m); p.scale((float) size, (float) size, (float) size);
            state.submit(p, out, bright ? BRIGHT : s.lightCoords, OverlayTexture.NO_OVERLAY, 0);
        }
        @Override public void particles(net.minecraft.core.particles.ParticleOptions particle, int count, double spread, double speed) {
            if (!s.fresh) return;
            var d = m.getTranslation(new Vector3f()).sub(s.base); var l = s.entity.level(); var dice = l.getRandom();
            for (int i = 0; i < count; i++) l.addAlwaysVisibleParticle(particle, true, s.entity.getX() + d.x + dice.nextGaussian() * spread, s.entity.getY() + d.y + dice.nextGaussian() * spread, s.entity.getZ() + d.z + dice.nextGaussian() * spread,
                dice.nextGaussian() * speed, dice.nextGaussian() * speed, dice.nextGaussian() * speed);
        }
        private double near() { var p = Minecraft.getInstance().player; return p == null ? 0 : java.lang.Math.max(0, 1 - p.distanceTo(s.entity) / 80); }
        @Override public void shake(double power) { shake = java.lang.Math.max(shake, power * near()); }
        @Override public void flash(int color, double light) { double f = light * java.lang.Math.min(1, near() * 1.3); if (f > flash) { flash = f; flashColor = color; } }

        private void picture(Matrix4f at, String name, int color, double light, Consumer<Faces> f) {
            if (light <= 0) return;
            var i = name.indexOf(':'); var id = i < 0 ? Mods.id("textures/" + name + ".png") : Identifier.fromNamespaceAndPath(name.substring(0, i), "textures/" + name.substring(i + 1) + ".png");
            submit(at, RenderTypes.eyes(id), color, light, f);
        }
        private void light(Matrix4f at, int color, double light, Consumer<Faces> f) { if (light > 0) submit(at, RenderTypes.beaconBeam(WHITE, true), color, light, f); }      // soft, and never hides what is behind it
        private void submit(Matrix4f at, RenderType type, int color, double light, Consumer<Faces> f) {
            var p = new PoseStack(); p.mulPose(at);
            out.submitCustomGeometry(p, type, (pose, buffer) -> f.accept(new Faces(pose, buffer, color, (float) java.lang.Math.min(1, light))));
        }
    }

    /** Puts corners in the buffer: x, y, z, the place in the picture, and how bright it is there. */
    record Faces(PoseStack.Pose pose, VertexConsumer out, int color, float light) {
        void face(float... p) { for (int i : new int[]{0, 1, 2, 3, 3, 2, 1, 0}) { int k = i * 6;
            tint(out.addVertex(pose, p[k], p[k + 1], p[k + 2]), p[k + 5]).setUv(p[k + 3], p[k + 4]).setOverlay(OverlayTexture.NO_OVERLAY).setLight(BRIGHT).setNormal(pose, 0, 1, 0); } }
        VertexConsumer tint(VertexConsumer v, float a) { return v.setColor((color >> 16 & 255) / 255f, (color >> 8 & 255) / 255f, (color & 255) / 255f, java.lang.Math.max(0, java.lang.Math.min(1, a * light))); }
        void quad(float... p) { face(p[0], p[1], p[2], 0, 0, p[3], p[4], p[5], p[6], 0, 1, p[7], p[8], p[9], p[10], 1, 1, p[11], p[12], p[13], p[14], 1, 0, p[15]); }
        void cone(float low, float high, float height, float a, float b) {
            int n = 10; for (int i = 0; i < n; i++) { double t = java.lang.Math.PI * 2 * i / n, u = java.lang.Math.PI * 2 * (i + 1) / n;
                float c = (float) java.lang.Math.cos(t), d = (float) java.lang.Math.sin(t), e = (float) java.lang.Math.cos(u), f = (float) java.lang.Math.sin(u);
                quad(c * low, 0, d * low, a, e * low, 0, f * low, a, e * high, height, f * high, b, c * high, height, d * high, b); }
        }
        void disc(float size) {
            float[] r = {0, 0.15f, 0.35f, 0.65f, 1}, a = {1, 0.72f, 0.36f, 0.1f, 0}; int n = 28;
            for (int k = 0; k < 4; k++) for (int i = 0; i < n; i++) { double t = java.lang.Math.PI * 2 * i / n, u = java.lang.Math.PI * 2 * (i + 1) / n;
                float c = (float) java.lang.Math.cos(t) * size, d = (float) java.lang.Math.sin(t) * size, e = (float) java.lang.Math.cos(u) * size, f = (float) java.lang.Math.sin(u) * size;
                quad(c * r[k], d * r[k], 0, a[k], e * r[k], f * r[k], 0, a[k], e * r[k + 1], f * r[k + 1], 0, a[k + 1], c * r[k + 1], d * r[k + 1], 0, a[k + 1]); }
        }
    }
}
