package pythonite.rt;

/** import time */
public final class PyTime {
    public static double time() { return System.currentTimeMillis() / 1000.0; }
    public static double perf_counter() { return System.nanoTime() / 1e9; }
}
