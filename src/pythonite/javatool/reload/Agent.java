package pythonite.reload;

/** `pythonite run` starts Minecraft with this, because only a Java agent may change code while it runs. */
public final class Agent {
    public static void premain(String args, java.lang.instrument.Instrumentation inst) {
        System.getProperties().put("pythonite.instrumentation", inst);
    }
}
