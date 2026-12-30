package pythonite.rt;

/** Function types used for Python's Callable[...]. F returns a value, A does not. */
public final class Fn {
    public interface F0<R> { R call(); }
    public interface F1<A, R> { R call(A a); }
    public interface F2<A, B, R> { R call(A a, B b); }
    public interface F3<A, B, C, R> { R call(A a, B b, C c); }
    public interface F4<A, B, C, D, R> { R call(A a, B b, C c, D d); }
    public interface A0 { void call(); }
    public interface A1<A> { void call(A a); }
    public interface A2<A, B> { void call(A a, B b); }
    public interface A3<A, B, C> { void call(A a, B b, C c); }
    public interface A4<A, B, C, D> { void call(A a, B b, C c, D d); }
}
