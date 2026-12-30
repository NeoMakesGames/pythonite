package pythonite.rt;

/** import math */
public final class PyMath {
    public static final double pi = Math.PI, e = Math.E, tau = 2 * Math.PI, inf = Double.POSITIVE_INFINITY, nan = Double.NaN;
    public static double sin(double x) { return Math.sin(x); }
    public static double cos(double x) { return Math.cos(x); }
    public static double tan(double x) { return Math.tan(x); }
    public static double asin(double x) { return Math.asin(x); }
    public static double acos(double x) { return Math.acos(x); }
    public static double atan(double x) { return Math.atan(x); }
    public static double atan2(double y, double x) { return Math.atan2(y, x); }
    public static double sqrt(double x) { return Math.sqrt(x); }
    public static double exp(double x) { return Math.exp(x); }
    public static double log(double x) { return Math.log(x); }
    public static double log(double x, double base) { return Math.log(x) / Math.log(base); }
    public static double log10(double x) { return Math.log10(x); }
    public static double log2(double x) { return Math.log(x) / Math.log(2); }
    public static double pow(double a, double b) { return Math.pow(a, b); }
    public static double hypot(double a, double b) { return Math.hypot(a, b); }
    public static double radians(double x) { return Math.toRadians(x); }
    public static double degrees(double x) { return Math.toDegrees(x); }
    public static double fabs(double x) { return Math.abs(x); }
    public static int floor(double x) { return (int) Math.floor(x); }
    public static int ceil(double x) { return (int) Math.ceil(x); }
    public static int trunc(double x) { return (int) x; }
    public static boolean isnan(double x) { return Double.isNaN(x); }
    public static boolean isinf(double x) { return Double.isInfinite(x); }
}
