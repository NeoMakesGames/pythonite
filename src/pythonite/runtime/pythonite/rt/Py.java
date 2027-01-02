package pythonite.rt;

import java.util.*;
import java.util.function.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/** Python semantics for Java values. Javac picks the right overload, so most calls are direct. */
public final class Py {
    public static Logger LOG = LoggerFactory.getLogger("pythonite");

    /** A variable that is changed by an inner function. */
    public static final class Ref<T> { public T v; public Ref(T v) { this.v = v; } }

    public record T2<A, B>(A a, B b) { public String toString() { return "(" + repr(a) + ", " + repr(b) + ")"; } }
    public record T3<A, B, C>(A a, B b, C c) { public String toString() { return "(" + repr(a) + ", " + repr(b) + ", " + repr(c) + ")"; } }
    public record T5<A, B, C, D, E>(A a, B b, C c, D d, E e) { public String toString() { return "(" + repr(a) + ", " + repr(b) + ", " + repr(c) + ", " + repr(d) + ", " + repr(e) + ")"; } }
    public record T4<A, B, C, D>(A a, B b, C c, D d) { public String toString() { return "(" + repr(a) + ", " + repr(b) + ", " + repr(c) + ", " + repr(d) + ")"; } }

    // ---- errors -------------------------------------------------------
    @SuppressWarnings("unchecked")
    public static <E extends Throwable> RuntimeException sneaky(Throwable t) throws E { throw (E) t; }
    public static class AssertionFailed extends RuntimeException { public AssertionFailed(String m) { super(m); } }
    public static class KeyError extends RuntimeException { public KeyError(String m) { super(m); } }

    // ---- truth and equality ------------------------------------------
    public static boolean truthy(boolean b) { return b; }
    public static boolean truthy(int i) { return i != 0; }
    public static boolean truthy(long i) { return i != 0; }
    public static boolean truthy(double d) { return d != 0; }
    public static boolean truthy(String s) { return s != null && !s.isEmpty(); }
    public static boolean truthy(Collection<?> c) { return c != null && !c.isEmpty(); }
    public static boolean truthy(Map<?, ?> m) { return m != null && !m.isEmpty(); }
    public static boolean truthy(Object o) {
        return switch (o) {
            case null -> false;
            case Boolean b -> b;
            case Number n -> n.doubleValue() != 0;
            case String s -> !s.isEmpty();
            case Collection<?> c -> !c.isEmpty();
            case Map<?, ?> m -> !m.isEmpty();
            case Optional<?> p -> p.isPresent();
            case net.minecraft.world.item.ItemStack s -> !s.isEmpty();
            default -> true;
        };
    }
    public static boolean eq(Object a, Object b) {
        if (a == b) return true;
        if (a == null || b == null) return false;
        if (a instanceof Number x && b instanceof Number y) return x.doubleValue() == y.doubleValue();
        if (a instanceof net.minecraft.world.item.ItemStack x && b instanceof net.minecraft.world.item.ItemStack y)
            return net.minecraft.world.item.ItemStack.matches(x, y);
        return a.equals(b);
    }
    @SuppressWarnings({"unchecked", "rawtypes"})
    public static int cmp(Object a, Object b) {
        if (a instanceof Number x && b instanceof Number y) return Double.compare(x.doubleValue(), y.doubleValue());
        return ((Comparable) a).compareTo(b);
    }

    // ---- numbers ------------------------------------------------------
    public static int floordiv(int a, int b) { return Math.floorDiv(a, b); }
    public static long floordiv(long a, long b) { return Math.floorDiv(a, b); }
    public static double floordiv(double a, double b) { return Math.floor(a / b); }
    public static int mod(int a, int b) { return Math.floorMod(a, b); }
    public static long mod(long a, long b) { return Math.floorMod(a, b); }
    public static double mod(double a, double b) { double r = a % b; return r != 0 && (r < 0) != (b < 0) ? r + b : r; }
    public static int pow(int a, int b) {
        if (b < 0) throw new ArithmeticException("int ** negative number; write float(x) ** y");
        int r = 1; while (b > 0) { if ((b & 1) == 1) r = Math.multiplyExact(r, a); b >>= 1; if (b > 0) a = Math.multiplyExact(a, a); } return r;
    }
    public static double pow(double a, double b) { return Math.pow(a, b); }
    public static int toInt(double d) { return (int) d; }
    public static int toInt(boolean b) { return b ? 1 : 0; }
    public static int toInt(String s) { return Integer.parseInt(s.strip()); }
    public static double toFloat(double d) { return d; }
    public static double toFloat(String s) { return Double.parseDouble(s.strip()); }
    public static int round(double d) { return (int) Math.rint(d); }
    public static double round(double d, int digits) { return new java.math.BigDecimal(Double.toString(d)).setScale(digits, java.math.RoundingMode.HALF_EVEN).doubleValue(); }
    public static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }
    public static int clamp(int v, int lo, int hi) { return Math.max(lo, Math.min(hi, v)); }

    // ---- text ---------------------------------------------------------
    public static String str(Object o) {
        return switch (o) {
            case null -> "None";
            case Boolean b -> b ? "True" : "False";
            case net.minecraft.network.chat.Component c -> c.getString();
            case net.minecraft.world.entity.Entity e -> e.getName().getString();
            case net.minecraft.core.Vec3i v -> v.getX() + ", " + v.getY() + ", " + v.getZ();
            case List<?> l -> { var j = new StringJoiner(", ", "[", "]"); for (var x : l) j.add(repr(x)); yield j.toString(); }
            case Map<?, ?> m -> { var j = new StringJoiner(", ", "{", "}"); m.forEach((k, v) -> j.add(repr(k) + ": " + repr(v))); yield j.toString(); }
            default -> o.toString();
        };
    }
    public static String repr(Object o) { return o instanceof String s ? "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'" : str(o); }
    /** Python format specs: [[fill]align][sign][0][width][,][.precision][type] */
    public static String fmt(Object o, String spec) {
        if (spec.isEmpty()) return str(o);
        var m = java.util.regex.Pattern.compile("(?:(.)?([<>^]))?([+ ])?(0)?(\\d+)?(,)?(?:\\.(\\d+))?([a-zA-Z%])?").matcher(spec);
        if (!m.matches()) throw new IllegalArgumentException("unsupported format: " + spec);
        String t = m.group(8) == null ? "" : m.group(8), s;
        if (o instanceof Number n) {
            String c = m.group(6) != null ? "," : "", g = m.group(3) != null ? m.group(3) : "";
            int p = m.group(7) == null ? 6 : Integer.parseInt(m.group(7));
            boolean whole = n instanceof Integer || n instanceof Long || n instanceof Short || n instanceof Byte;
            s = switch (t) {
                case "f", "F" -> String.format(Locale.ROOT, "%" + g + c + "." + p + "f", n.doubleValue());
                case "e" -> String.format(Locale.ROOT, "%" + g + "." + p + "e", n.doubleValue());
                case "%" -> String.format(Locale.ROOT, "%" + g + "." + p + "f", n.doubleValue() * 100) + "%";
                case "x" -> Long.toHexString(n.longValue());
                case "X" -> Long.toHexString(n.longValue()).toUpperCase(Locale.ROOT);
                case "b" -> Long.toBinaryString(n.longValue());
                default -> whole ? String.format(Locale.ROOT, "%" + g + c + "d", n.longValue())
                    : m.group(7) != null ? String.format(Locale.ROOT, "%" + g + c + "." + p + "f", n.doubleValue()) : g.equals("+") && n.doubleValue() >= 0 ? "+" + n : n.toString();
            };
        } else { s = str(o); if (m.group(7) != null) s = s.substring(0, Math.min(s.length(), Integer.parseInt(m.group(7)))); }
        int w = m.group(5) == null ? 0 : Integer.parseInt(m.group(5));
        if (s.length() >= w) return s;
        String fill = m.group(1) != null ? m.group(1) : m.group(4) != null ? "0" : " ";
        String al = m.group(2) != null ? m.group(2) : o instanceof Number ? ">" : "<";
        int pad = w - s.length();
        return switch (al) {
            case "<" -> s + fill.repeat(pad);
            case "^" -> fill.repeat(pad / 2) + s + fill.repeat(pad - pad / 2);
            default -> fill.equals("0") && !s.isEmpty() && "+-".indexOf(s.charAt(0)) >= 0 ? s.charAt(0) + "0".repeat(pad) + s.substring(1) : fill.repeat(pad) + s;
        };
    }
    public static void print(Object... a) { var j = new StringJoiner(" "); for (var x : a) j.add(str(x)); LOG.info(j.toString()); }
    public static String chr(int c) { return Character.toString(c); }
    public static int ord(String s) { return s.codePointAt(0); }
    public static String mul(String s, int n) { return s.repeat(Math.max(0, n)); }

    // ---- collections --------------------------------------------------
    @SafeVarargs public static <T> List<T> list(T... a) { var l = new ArrayList<T>(a.length); Collections.addAll(l, a); return l; }
    public static <T> List<T> toList(Iterable<? extends T> it) { var l = new ArrayList<T>(); for (T t : it) l.add(t); return l; }
    public static List<String> toList(String s) { var l = new ArrayList<String>(); for (int i = 0; i < s.length(); i++) l.add(s.substring(i, i + 1)); return l; }
    public static <T> List<T> toList(T[] a) { return new ArrayList<>(Arrays.asList(a)); }
    @SafeVarargs public static <T> Set<T> set(T... a) { var l = new LinkedHashSet<T>(); Collections.addAll(l, a); return l; }
    public static <T> Set<T> toSet(Iterable<? extends T> it) { var l = new LinkedHashSet<T>(); for (T t : it) l.add(t); return l; }
    public static <K, V> Map<K, V> dict() { return new LinkedHashMap<>(); }
    public static <K, V> Map<K, V> put(Map<K, V> m, K k, V v) { m.put(k, v); return m; }
    public static <K, V> Map<K, V> toDict(Map<? extends K, ? extends V> m) { return new LinkedHashMap<>(m); }
    public static <T> List<T> concat(List<? extends T> a, List<? extends T> b) { var l = new ArrayList<T>(a); l.addAll(b); return l; }
    public static <T> List<T> mul(List<T> a, int n) { var l = new ArrayList<T>(); for (int i = 0; i < n; i++) l.addAll(a); return l; }

    public static int len(String s) { return s.length(); }
    public static int len(Collection<?> c) { return c.size(); }
    public static int len(Map<?, ?> c) { return c.size(); }
    public static int len(Object[] c) { return c.length; }
    public static int len(Iterable<?> c) { int n = 0; for (var x : c) n++; return n; }

    static int ix(int i, int n, String what) {
        int j = i < 0 ? i + n : i;
        if (j < 0 || j >= n) throw new IndexOutOfBoundsException(what + " index " + i + " is out of range (length " + n + ")");
        return j;
    }
    public static <T> T get(List<T> l, int i) { return l.get(ix(i, l.size(), "list")); }
    public static String get(String s, int i) { int j = ix(i, s.length(), "text"); return s.substring(j, j + 1); }
    public static <T> T get(T[] l, int i) { return l[ix(i, l.length, "array")]; }
    public static <K, V> V get(Map<K, V> m, Object k) {
        V v = m.get(k);
        if (v == null && !m.containsKey(k)) throw new KeyError("key not found: " + repr(k));
        return v;
    }
    public static <T> void setItem(List<T> l, int i, T v) { l.set(ix(i, l.size(), "list"), v); }
    public static <T> void setItem(T[] l, int i, T v) { l[ix(i, l.length, "array")] = v; }
    public static <K, V> void setItem(Map<K, V> m, K k, V v) { m.put(k, v); }
    public static void delItem(List<?> l, int i) { l.remove(ix(i, l.size(), "list")); }
    public static void delItem(Map<?, ?> m, Object k) { if (!m.containsKey(k)) throw new KeyError("key not found: " + repr(k)); m.remove(k); }

    static int[] sl(Integer a, Integer b, int step, int n) {
        int s, e;
        if (step > 0) { s = a == null ? 0 : a < 0 ? Math.max(0, a + n) : Math.min(a, n); e = b == null ? n : b < 0 ? Math.max(0, b + n) : Math.min(b, n); }
        else { s = a == null ? n - 1 : a < 0 ? a + n : Math.min(a, n - 1); e = b == null ? -1 : b < 0 ? Math.max(-1, b + n) : b; }
        return new int[]{s, e};
    }
    public static <T> List<T> slice(List<T> l, Integer a, Integer b, int step) {
        int[] r = sl(a, b, step, l.size()); var o = new ArrayList<T>();
        for (int i = r[0]; step > 0 ? i < r[1] : i > r[1]; i += step) o.add(l.get(i));
        return o;
    }
    public static String slice(String l, Integer a, Integer b, int step) {
        int[] r = sl(a, b, step, l.length()); var o = new StringBuilder();
        for (int i = r[0]; step > 0 ? i < r[1] : i > r[1]; i += step) o.append(l.charAt(i));
        return o.toString();
    }

    public static boolean in(Object x, Collection<?> c) {
        if (c.contains(x)) return true;
        if (x instanceof Number || x instanceof net.minecraft.world.item.ItemStack) for (var y : c) if (eq(x, y)) return true;
        return false;
    }
    public static boolean in(Object x, Map<?, ?> c) { return c.containsKey(x); }
    public static boolean in(String x, String c) { return c.contains(x); }
    public static boolean in(Object x, Iterable<?> c) { for (var y : c) if (eq(x, y)) return true; return false; }

    public static List<Integer> range(int n) { return range(0, n, 1); }
    public static List<Integer> range(int a, int b) { return range(a, b, 1); }
    public static List<Integer> range(int a, int b, int s) {
        if (s == 0) throw new IllegalArgumentException("range() step must not be zero");
        var l = new ArrayList<Integer>(); for (int i = a; s > 0 ? i < b : i > b; i += s) l.add(i); return l;
    }
    public static <T> Iterable<T2<Integer, T>> enumerate(Iterable<? extends T> it, int start) {
        return () -> new Iterator<>() {
            final Iterator<? extends T> i = it.iterator(); int n = start;
            public boolean hasNext() { return i.hasNext(); }
            public T2<Integer, T> next() { return new T2<>(n++, i.next()); }
        };
    }
    public static <A, B> Iterable<T2<A, B>> zip(Iterable<? extends A> a, Iterable<? extends B> b) {
        return () -> new Iterator<>() {
            final Iterator<? extends A> i = a.iterator(); final Iterator<? extends B> j = b.iterator();
            public boolean hasNext() { return i.hasNext() && j.hasNext(); }
            public T2<A, B> next() { return new T2<>(i.next(), j.next()); }
        };
    }
    public static <T> List<T> sorted(Iterable<? extends T> it, Function<? super T, ?> key, boolean reverse) {
        List<T> l = toList(it);
        Comparator<T> c = key == null ? Py::cmp : (a, b) -> cmp(key.apply(a), key.apply(b));
        l.sort(reverse ? c.reversed() : c);
        return l;
    }
    public static <T> List<T> reversed(Iterable<? extends T> it) { List<T> l = toList(it); Collections.reverse(l); return l; }
    public static <T> T min(Iterable<? extends T> it, Function<? super T, ?> key) { return best(it, key, -1); }
    public static <T> T max(Iterable<? extends T> it, Function<? super T, ?> key) { return best(it, key, 1); }
    static <T> T best(Iterable<? extends T> it, Function<? super T, ?> key, int sign) {
        T r = null; Object rk = null; boolean any = false;
        for (T t : it) { Object k = key == null ? t : key.apply(t); if (!any || cmp(k, rk) * sign > 0) { r = t; rk = k; any = true; } }
        if (!any) throw new NoSuchElementException("min()/max() of an empty list");
        return r;
    }
    public static int sumInt(Iterable<Integer> it) { int s = 0; for (int i : it) s += i; return s; }
    public static double sumFloat(Iterable<? extends Number> it) { double s = 0; for (var i : it) s += i.doubleValue(); return s; }
    public static boolean any(Iterable<?> it) { for (var x : it) if (truthy(x)) return true; return false; }
    public static boolean all(Iterable<?> it) { for (var x : it) if (!truthy(x)) return false; return true; }
    public static <T> T run(Supplier<T> s) { return s.get(); }
    public static void check(boolean ok, String msg) { if (!ok) throw new AssertionFailed(msg); }
}
