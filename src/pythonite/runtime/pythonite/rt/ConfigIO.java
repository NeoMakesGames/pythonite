package pythonite.rt;

import com.google.gson.*;
import java.lang.reflect.*;
import java.nio.file.*;
import net.fabricmc.loader.api.FabricLoader;

/** @mod.config: reads and writes config/<mod>.json from a class's static fields. */
public final class ConfigIO {
    static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    public static void load(Class<?> c) {
        Path f = FabricLoader.getInstance().getConfigDir().resolve(Mods.MOD + ".json");
        try {
            if (Files.exists(f)) {
                var o = JsonParser.parseString(Files.readString(f)).getAsJsonObject();
                for (Field x : c.getDeclaredFields())
                    if (use(x) && o.has(x.getName()))
                        try { x.set(null, GSON.fromJson(o.get(x.getName()), x.getGenericType())); }
                        catch (RuntimeException e) { Py.LOG.warn("config/{}.json: \"{}\" has a wrong value, using the default", Mods.MOD, x.getName()); }
            }
        } catch (Exception e) { Py.LOG.error("Could not read config/{}.json, using the defaults. Fix or delete the file.", Mods.MOD, e); return; }
        save(c);
    }
    public static void save(Class<?> c) {
        try {
            var o = new JsonObject();
            for (Field x : c.getDeclaredFields()) if (use(x)) o.add(x.getName(), GSON.toJsonTree(x.get(null), x.getGenericType()));
            Path f = FabricLoader.getInstance().getConfigDir().resolve(Mods.MOD + ".json");
            Files.createDirectories(f.getParent());
            Files.writeString(f, GSON.toJson(o));
        } catch (Exception e) { Py.LOG.error("Could not write the config", e); }
    }
    private static boolean use(Field x) { int m = x.getModifiers(); return Modifier.isStatic(m) && !Modifier.isFinal(m) && Modifier.isPublic(m) && !x.isSynthetic(); }
}
