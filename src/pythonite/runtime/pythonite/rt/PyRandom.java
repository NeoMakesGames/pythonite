package pythonite.rt;

import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

/** import random */
public final class PyRandom {
    static Random r() { return ThreadLocalRandom.current(); }
    public static double random() { return r().nextDouble(); }
    public static double uniform(double a, double b) { return a + (b - a) * r().nextDouble(); }
    public static double gauss(double mu, double sigma) { return mu + sigma * r().nextGaussian(); }
    public static int randint(int a, int b) { return a + r().nextInt(b - a + 1); }
    public static int randrange(int n) { return r().nextInt(n); }
    public static int randrange(int a, int b) { return a + r().nextInt(b - a); }
    public static <T> T choice(List<T> l) { if (l.isEmpty()) throw new NoSuchElementException("choice() from an empty list"); return l.get(r().nextInt(l.size())); }
    public static <T> List<T> sample(Collection<T> c, int n) { var l = new ArrayList<>(c); Collections.shuffle(l, r()); return new ArrayList<>(l.subList(0, n)); }
    public static void shuffle(List<?> l) { Collections.shuffle(l, r()); }
}
