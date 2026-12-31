package pythonite.rt;

import com.google.gson.*;
import com.mojang.blaze3d.vertex.PoseStack;
import java.lang.Math;
import java.util.*;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.resources.Identifier;
import org.joml.*;

/** A model from Blockbench, made ready by bbmodel.py. */
final class Model {
    /** Corners: x y z u v, four times, then the direction it faces. */
    record Face(int texture, float[] p) {}
    record Bone(String name, int parent, float[] at, float[] turn, List<Face> faces) {}
    /** Values for each tick: rotation, position and scale of some bones. */
    record Move(int length, String loop, Map<Integer, float[][]> bones) {
        double time(double t) { return loop.equals("loop") ? t - Math.floor(t / length) * length : Math.max(0, Math.min(t, length)); }
        boolean over(double t) { return loop.equals("once") && t >= length; }
    }
    /** One animation at one moment. */
    record Part(Move move, double time, double weight, boolean instead) {}

    private static final Map<String, Model> LOADED = new HashMap<>();
    final Identifier[] textures; final Bone[] bones; final Map<String, Move> moves = new LinkedHashMap<>();
    int head = -1;

    static void clear() { LOADED.clear(); }
    static Model get(String name) {
        return LOADED.computeIfAbsent(name, n -> {
            var id = Mods.id("pythonite/" + n + ".json");
            try (var in = Minecraft.getInstance().getResourceManager().openAsReader(id)) { return new Model(JsonParser.parseReader(in).getAsJsonObject()); }
            catch (java.io.IOException e) { throw new IllegalArgumentException("there is no model \"" + n + "\". Save it in Blockbench as models/" + n + ".bbmodel"); }
        });
    }
    private Model(JsonObject d) {
        textures = d.getAsJsonArray("textures").asList().stream().map(x -> Identifier.parse(x.getAsString())).toArray(Identifier[]::new);
        var list = new ArrayList<Bone>();
        for (var x : d.getAsJsonArray("bones")) {
            var b = x.getAsJsonObject(); var faces = new ArrayList<Face>();
            for (var f : b.getAsJsonArray("faces")) { var a = floats(f.getAsJsonArray()); faces.add(new Face((int) a[0], Arrays.copyOfRange(a, 1, a.length))); }
            if (b.get("name").getAsString().equalsIgnoreCase("head")) head = list.size();
            list.add(new Bone(b.get("name").getAsString(), b.get("parent").getAsInt(), floats(b.getAsJsonArray("at")), floats(b.getAsJsonArray("turn")), faces));
        }
        bones = list.toArray(Bone[]::new);
        for (var a : d.getAsJsonObject("animations").entrySet()) {
            var o = a.getValue().getAsJsonObject(); var m = new HashMap<Integer, float[][]>();
            for (var b : o.getAsJsonObject("bones").entrySet()) {
                var v = new float[3][]; int i = 0;
                for (var k : List.of("r", "p", "s")) { var t = b.getValue().getAsJsonObject().get(k); v[i++] = t == null ? null : floats(t.getAsJsonArray()); }
                m.put(Integer.parseInt(b.getKey()), v);
            }
            moves.put(a.getKey(), new Move(o.get("length").getAsInt(), o.get("loop").getAsString(), m));
        }
    }
    private static float[] floats(JsonArray a) { var f = new float[a.size()]; for (int i = 0; i < f.length; i++) f[i] = a.get(i).getAsFloat(); return f; }

    /** Where each bone is, after mixing the animations. An `instead` part pushes the others away from the bones it moves. */
    Matrix4f[] pose(Matrix4f root, List<Part> parts, float headX, float headY) {
        var out = new Matrix4f[bones.length];
        for (int i = 0; i < bones.length; i++) {
            var b = bones[i]; var v = new double[]{0, 0, 0, 0, 0, 0, 1, 1, 1};
            for (var p : parts) {
                var t = p.move.bones.get(i); if (t == null || p.weight <= 0) continue;
                for (int k = 0; k < 9; k++) {
                    var track = t[k / 3]; double rest = k > 5 ? 1 : 0; if (track == null) continue;
                    double at = track.length == 3 ? 0 : p.move.time(p.time); int f = Math.min((int) at, track.length / 3 - 1), g = Math.min(f + 1, track.length / 3 - 1);
                    double x = track[f * 3 + k % 3] + (track[g * 3 + k % 3] - track[f * 3 + k % 3]) * (at - f);
                    v[k] = p.instead ? v[k] + (x - v[k]) * p.weight : v[k] + (x - rest) * p.weight;
                }
            }
            if (i == head) { v[0] += headX; v[1] += headY; }
            var m = new Matrix4f(b.parent < 0 ? root : out[b.parent]);
            m.translate((float) (b.at[0] + v[3]), (float) (b.at[1] + v[4]), (float) (b.at[2] + v[5]));
            m.rotateZYX(rad(b.turn[2] + v[2]), rad(b.turn[1] + v[1]), rad(b.turn[0] + v[0]));
            out[i] = m.scale((float) v[6], (float) v[7], (float) v[8]);
        }
        return out;
    }
    private static float rad(double d) { return (float) Math.toRadians(d); }

    void draw(Matrix4f[] pose, SubmitNodeCollector out, int light, int overlay, int color) {
        for (int t = 0; t < textures.length; t++) {
            int now = t;
            out.submitCustomGeometry(new PoseStack(), RenderTypes.entityCutout(textures[t]), (at, buffer) -> {
                var p = new Vector3f(); var n = new Vector3f();
                for (int i = 0; i < bones.length; i++) for (var f : bones[i].faces) {
                    if (f.texture != now) continue;
                    pose[i].transformDirection(n.set(f.p[20], f.p[21], f.p[22])).normalize();
                    for (int k = 0; k < 20; k += 5) {
                        pose[i].transformPosition(p.set(f.p[k], f.p[k + 1], f.p[k + 2]));
                        buffer.addVertex(p.x, p.y, p.z, color, f.p[k + 3], f.p[k + 4], overlay, light, n.x, n.y, n.z);
                    }
                }
            });
        }
    }
}
