package pythonite.reload;

import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.PrintStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import net.fabricmc.loader.api.entrypoint.PreLaunchEntrypoint;
import org.apache.logging.log4j.Level;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.core.LogEvent;
import org.apache.logging.log4j.core.Logger;
import org.apache.logging.log4j.core.appender.AbstractAppender;
import org.apache.logging.log4j.core.config.Property;

/**
 * Picks what someone writing the mod wants to see out of Minecraft's log: what the mod prints and logs, and warnings
 * and errors that are about it. `pythonite run` shows only these lines; the whole log is in run/logs/latest.log.
 * It runs before Minecraft, so that nothing the mod says while starting is missed.
 */
public final class Console implements PreLaunchEntrypoint {
    /** what the lines to show begin with */
    private static final char MARK = '\u0002';

    @Override
    public void onPreLaunch() {
        String id = System.getProperty("pythonite.mod.id"), name = System.getProperty("pythonite.mod.name");
        if (id == null || name == null) return;
        var out = new PrintStream(new FileOutputStream(FileDescriptor.out), true, StandardCharsets.UTF_8);
        var appender = new AbstractAppender("Pythonite", null, null, true, Property.EMPTY_ARRAY) {
            @Override
            public void append(LogEvent e) {
                String from = e.getLoggerName(), text = e.getMessage().getFormattedMessage();
                boolean bad = e.getLevel().isMoreSpecificThan(Level.WARN);
                var trace = new StringWriter();
                if (e.getThrown() != null) e.getThrown().printStackTrace(new PrintWriter(trace));
                boolean own = name.equals(from) || "pythonite".equals(from);
                if (!(own && e.getLevel().isMoreSpecificThan(Level.INFO) || bad && about(text + "\n" + trace, id))) return;
                var lines = new StringBuilder();
                String first = (bad ? (e.getLevel().isMoreSpecificThan(Level.ERROR) ? "error: " : "warning: ") : "") + text;
                for (String l : first.split("\n")) lines.append(MARK).append(l).append('\n');
                // of a stack trace: what went wrong, and where in the mod
                for (String l : trace.toString().split("\n")) {
                    if (!l.isBlank() && (!l.startsWith("\t") || l.contains("pythonite.mods."))) lines.append(MARK).append("  ").append(l.strip()).append('\n');
                }
                out.print(lines);
            }
        };
        appender.start();
        var root = (Logger) LogManager.getRootLogger();
        root.addAppender(appender);
    }

    private static boolean about(String text, String id) {
        return text.contains("pythonite.mods.") || java.util.regex.Pattern.compile("(?<![\\w-])" + id + "[:/]").matcher(text).find();
    }
}
