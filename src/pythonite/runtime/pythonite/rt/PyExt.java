package pythonite.rt;

import java.util.*;
import java.util.function.Function;

/** Python's methods for str, list, dict and set. */
public final class PyExt {
    public static String upper(String s) { return s.toUpperCase(Locale.ROOT); }
    public static String lower(String s) { return s.toLowerCase(Locale.ROOT); }
    public static String title(String s) { var b = new StringBuilder(); boolean up = true; for (char c : s.toCharArray()) { b.append(up ? Character.toUpperCase(c) : Character.toLowerCase(c)); up = !Character.isLetter(c); } return b.toString(); }
    public static String capitalize(String s) { return s.isEmpty() ? s : s.substring(0, 1).toUpperCase(Locale.ROOT) + s.substring(1).toLowerCase(Locale.ROOT); }
    public static String lstrip(String s) { return s.stripLeading(); }
    public static String rstrip(String s) { return s.stripTrailing(); }
    public static boolean startswith(String s, String p) { return s.startsWith(p); }
    public static boolean endswith(String s, String p) { return s.endsWith(p); }
    public static int find(String s, String p) { return s.indexOf(p); }
    public static int count(String s, String p) { int n = 0; for (int i = s.indexOf(p); i >= 0; i = s.indexOf(p, i + p.length())) n++; return n; }
    public static boolean isdigit(String s) { return !s.isEmpty() && s.chars().allMatch(Character::isDigit); }
    public static boolean isalpha(String s) { return !s.isEmpty() && s.chars().allMatch(Character::isLetter); }
    public static String zfill(String s, int n) { return "0".repeat(Math.max(0, n - s.length())) + s; }
    public static String replace(String s, String a, String b) { return s.replace(a, b); }
    public static List<String> split(String s) { return s.isBlank() ? new ArrayList<>() : new ArrayList<>(Arrays.asList(s.strip().split("\\s+"))); }
    public static List<String> split(String s, String sep) { return new ArrayList<>(Arrays.asList(s.split(java.util.regex.Pattern.quote(sep), -1))); }
    public static List<String> split(String s, String sep, int max) { return new ArrayList<>(Arrays.asList(s.split(java.util.regex.Pattern.quote(sep), max + 1))); }
    public static List<String> splitlines(String s) { return new ArrayList<>(s.lines().toList()); }
    public static String join(String sep, Iterable<String> it) { return String.join(sep, it); }

    public static <T> void append(List<T> l, T v) { l.add(v); }
    public static <T> void extend(List<T> l, Iterable<? extends T> it) { for (T t : Py.<T>toList(it)) l.add(t); }
    public static <T> void insert(List<T> l, int i, T v) { l.add(Math.max(0, Math.min(l.size(), i < 0 ? i + l.size() : i)), v); }
    public static <T> T pop(List<T> l) { if (l.isEmpty()) throw new IndexOutOfBoundsException("pop from an empty list"); return l.remove(l.size() - 1); }
    public static <T> T pop(List<T> l, int i) { return l.remove(Py.ix(i, l.size(), "list")); }
    public static void remove(List<?> l, Object v) { if (!l.remove(v)) throw new NoSuchElementException(Py.repr(v) + " is not in the list"); }
    public static int index(List<?> l, Object v) { int i = l.indexOf(v); if (i < 0) throw new NoSuchElementException(Py.repr(v) + " is not in the list"); return i; }
    public static int count(List<?> l, Object v) { int n = 0; for (var x : l) if (Py.eq(x, v)) n++; return n; }
    public static void reverse(List<?> l) { Collections.reverse(l); }
    public static <T> void sort(List<T> l, @Opt("null") Function<? super T, ?> key, @Opt("false") boolean reverse) { var s = Py.sorted(l, key, reverse); l.clear(); l.addAll(s); }
    public static <T> List<T> copy(List<T> l) { return new ArrayList<>(l); }

    public static <K, V> Set<Map.Entry<K, V>> items(Map<K, V> m) { return m.entrySet(); }
    public static <K, V> Set<K> keys(Map<K, V> m) { return m.keySet(); }
    public static <K, V> V get(Map<K, V> m, Object k) { return m.get(k); }
    public static <K, V> V get(Map<K, V> m, Object k, V d) { V v = m.get(k); return v == null ? d : v; }
    public static <K, V> V pop(Map<K, V> m, Object k) { Py.get(m, k); return m.remove(k); }
    public static <K, V> V pop(Map<K, V> m, Object k, V d) { V v = m.remove(k); return v == null ? d : v; }
    public static <K, V> V setdefault(Map<K, V> m, K k, V d) { V v = m.putIfAbsent(k, d); return v == null ? d : v; }
    public static <K, V> void update(Map<K, V> m, Map<? extends K, ? extends V> o) { m.putAll(o); }
    public static <K, V> Map<K, V> copy(Map<K, V> m) { return new LinkedHashMap<>(m); }

    public static void discard(Set<?> s, Object v) { s.remove(v); }
    public static <T> Set<T> union(Set<T> a, Iterable<? extends T> b) { Set<T> s = Py.toSet(a); for (T t : b) s.add(t); return s; }
    public static <T> Set<T> intersection(Set<T> a, Collection<?> b) { Set<T> s = Py.toSet(a); s.retainAll(b); return s; }
    public static <T> Set<T> difference(Set<T> a, Collection<?> b) { Set<T> s = Py.toSet(a); s.removeAll(b); return s; }
}
