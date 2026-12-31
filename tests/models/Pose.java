package pythonite.rt;

import com.google.gson.*;
import java.nio.file.*;
import java.util.*;
import org.joml.*;

/** For test_models.py: poses a converted model with the game's own code and prints where the corners of each bone are. */
public class Pose {
    public static void main(String[] args) throws Exception {
        var make = Model.class.getDeclaredConstructor(JsonObject.class);
        make.setAccessible(true);
        var model = make.newInstance(JsonParser.parseString(Files.readString(Path.of(args[0]))).getAsJsonObject());
        var out = new JsonObject();
        for (int i = 1; i < args.length; i++) {
            var at = args[i].split(":");
            var move = model.moves.get(at[0]);
            var pose = model.pose(new Matrix4f(), List.of(new Model.Part(move, Double.parseDouble(at[1]) * 20, 1, false)), 0, 0);
            var bones = new JsonObject();
            for (int b = 0; b < model.bones.length; b++) {
                var points = new JsonArray();
                for (var f : model.bones[b].faces()) for (int k = 0; k < 20; k += 5) {
                    var p = pose[b].transformPosition(new Vector3f(f.p()[k], f.p()[k + 1], f.p()[k + 2]));
                    var a = new JsonArray(); a.add(p.x); a.add(p.y); a.add(p.z); points.add(a);
                }
                if (!points.isEmpty()) bones.add(model.bones[b].name(), points);
            }
            out.add(args[i], bones);
        }
        System.out.println(out);
    }
}
