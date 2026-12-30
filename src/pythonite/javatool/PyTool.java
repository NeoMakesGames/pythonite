import java.io.*;
import java.lang.classfile.*;
import java.lang.classfile.attribute.*;
import java.lang.classfile.instruction.LineNumber;
import java.lang.constant.*;
import java.lang.reflect.AccessFlag;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import javax.tools.*;

/**
 * Pythonite's helper for everything that needs a JDK:
 *   index  - read class signatures out of jars (and the JDK) into a tab separated file
 *   widen  - apply access wideners to a jar, so javac sees the same access as the running game
 *   fits   - would classes made for one Minecraft version also work in another?
 *   build  - widen single classes, run javac, then rewrite line numbers to point at Python files
 * It uses only the JDK (java.lang.classfile is final since Java 24).
 */
public class PyTool {
    static final int PRIVATE = 2, PROTECTED = 4, PUBLIC = 1, FINAL = 16, SYNTHETIC = 0x1000;

    public static void main(String[] a) throws Exception {
        switch (a[0]) {
            case "index" -> index(Path.of(a[1]), Arrays.asList(a).subList(2, a.length));
            case "widen" -> widenJar(Path.of(a[1]), Path.of(a[2]), Files.readAllLines(Path.of(a[3])));
            case "build" -> System.exit(build(Path.of(a[1])));
            case "fits" -> fits(Path.of(a[1]), Path.of(a[2]), a[3].split(File.pathSeparator), a[4].split(File.pathSeparator));
            default -> throw new IllegalArgumentException(a[0]);
        }
    }

    // ---------------------------------------------------------------- fits

    /** The classes of one Minecraft version and its Fabric API. */
    static final class Side {
        final Map<String, ZipFile> where = new HashMap<>(); final Map<String, ClassModel> read = new HashMap<>();
        Side(String[] jars) throws IOException {
            for (var j : jars) { var z = new ZipFile(j); z.stream().filter(e -> e.getName().endsWith(".class")).forEach(e -> where.putIfAbsent(e.getName().substring(0, e.getName().length() - 6), z)); }
        }
        ClassModel get(String n) {
            var z = where.get(n); if (z == null) return null;
            return read.computeIfAbsent(n, k -> { try (var in = z.getInputStream(z.getEntry(k + ".class"))) { return ClassFile.of().parse(in.readAllBytes()); } catch (IOException e) { throw new UncheckedIOException(e); } });
        }
        /** Every class above this one, itself first. */
        void walk(String n, java.util.function.Consumer<String> f, Set<String> done) {
            if (!done.add(n)) return; f.accept(n); var c = get(n); if (c == null) return;
            c.superclass().ifPresent(s -> walk(s.asInternalName(), f, done)); for (var i : c.interfaces()) walk(i.asInternalName(), f, done);
        }
        boolean has(String owner, String name, String desc) {
            var ok = new boolean[1];
            walk(owner, n -> {
                var c = get(n);
                if (c == null) { if (!n.equals("java/lang/Object") || OBJECT.contains(name)) ok[0] = true; return; }
                if (desc.startsWith("(")) { for (var m : c.methods()) if (m.methodName().equalsString(name) && m.methodType().equalsString(desc)) ok[0] = true; }
                else for (var m : c.fields()) if (m.fieldName().equalsString(name) && m.fieldType().equalsString(desc)) ok[0] = true;
            }, new HashSet<>());
            return ok[0];
        }
        /** Methods with this flag that a class would inherit. */
        Set<String> flagged(String owner, AccessFlag f) {
            var out = new TreeSet<String>();
            walk(owner, n -> { var c = get(n); if (c != null) for (var m : c.methods()) if (m.flags().has(f)) out.add(m.methodName() + " " + m.methodType()); }, new HashSet<>());
            return out;
        }
    }
    static final Set<String> OBJECT = Set.of("hashCode", "equals", "toString", "getClass", "clone", "finalize", "notify", "notifyAll", "wait", "<init>");

    static void fits(Path classes, Path widener, String[] now, String[] old) throws Exception {
        var a = new Side(now); var b = new Side(old); var bad = new TreeSet<String>();
        List<Path> files; try (var s = Files.walk(classes)) { files = s.filter(p -> p.toString().endsWith(".class")).toList(); }
        for (var p : files) {
            var c = ClassFile.of().parse(p); var sup = new ArrayList<String>();
            c.superclass().ifPresent(s -> sup.add(s.asInternalName())); for (var i : c.interfaces()) sup.add(i.asInternalName());
            for (var e : c.constantPool()) {
                switch (e) {
                    case java.lang.classfile.constantpool.ClassEntry k -> { if (a.get(k.asInternalName()) != null && b.get(k.asInternalName()) == null) bad.add(k.asInternalName()); }
                    case java.lang.classfile.constantpool.MemberRefEntry m -> member(a, b, m.owner().asInternalName(), m.name().stringValue(), m.type().stringValue(), bad);
                    case java.lang.classfile.constantpool.InvokeDynamicEntry d -> {       // a lambda: the method it stands for
                        var t = d.type().stringValue(); var i = t.substring(t.lastIndexOf(')') + 1); var args = d.bootstrap().arguments();
                        if (i.startsWith("L") && !args.isEmpty() && args.get(0) instanceof java.lang.classfile.constantpool.MethodTypeEntry mt) member(a, b, i.substring(1, i.length() - 1), d.name().stringValue(), mt.descriptor().stringValue(), bad);
                    }
                    default -> { }
                }
            }
            for (var s : sup) {
                if (a.get(s) == null || b.get(s) == null) continue;
                for (var m : c.methods()) if (!m.flags().has(AccessFlag.STATIC) && !m.methodName().equalsString("<init>")) member(a, b, s, m.methodName().stringValue(), m.methodType().stringValue(), bad);
                var more = b.flagged(s, AccessFlag.ABSTRACT); more.removeAll(a.flagged(s, AccessFlag.ABSTRACT));
                if (!c.flags().has(AccessFlag.ABSTRACT)) for (var m : more) bad.add(s + "." + m.split(" ")[0]);
            }
            for (var t : mixed(c)) {
                var x = a.get(t); var y = b.get(t); if (x == null || y == null) { if (x != null) bad.add(t); continue; }
                for (var m : c.methods()) for (var an : notes(m)) for (var w : strings(an, "method")) {
                    int k = w.indexOf('('); var n = k < 0 ? w : w.substring(0, k); n = n.substring(n.lastIndexOf(';') + 1);
                    if (!body(x, n).equals(body(y, n))) bad.add(t + "." + n + " (changed by a mixin)");
                }
            }
        }
        for (var l : Files.readAllLines(widener)) {
            var w = l.trim().split("\\s+");
            if (w.length == 5 && (w[1].equals("method") || w[1].equals("field"))) member(a, b, w[2], w[3], w[4], bad);
            else if (w.length == 3 && w[1].equals("class") && a.get(w[2]) != null && b.get(w[2]) == null) bad.add(w[2]);
        }
        bad.forEach(System.out::println);
    }
    static void member(Side a, Side b, String owner, String name, String desc, Set<String> bad) {
        if (a.get(owner) == null) return;
        if (b.get(owner) == null) bad.add(owner);
        else if (a.has(owner, name, desc) && !b.has(owner, name, desc)) bad.add(owner + "." + name);
    }
    static List<Annotation> notes(AttributedElement e) {
        var out = new ArrayList<Annotation>();
        e.findAttribute(Attributes.runtimeVisibleAnnotations()).ifPresent(x -> out.addAll(x.annotations())); e.findAttribute(Attributes.runtimeInvisibleAnnotations()).ifPresent(x -> out.addAll(x.annotations()));
        return out;
    }
    static List<String> mixed(ClassModel c) {
        for (var n : notes(c)) if (n.className().equalsString("Lorg/spongepowered/asm/mixin/Mixin;")) {
            var out = new ArrayList<String>();
            for (var t : strings(n, "value")) out.add(t.substring(1, t.length() - 1)); for (var t : strings(n, "targets")) out.add(t.replace('.', '/'));
            return out;
        }
        return List.of();
    }
    static List<String> strings(Annotation n, String key) {
        var out = new ArrayList<String>();
        for (var e : n.elements()) if (e.name().equalsString(key)) for (var v : e.value() instanceof AnnotationValue.OfArray l ? l.values() : List.of(e.value()))
            if (v instanceof AnnotationValue.OfString s) out.add(s.stringValue()); else if (v instanceof AnnotationValue.OfClass k) out.add(k.className().stringValue());
        return out;
    }
    /** What the methods with this name do, to compare them. */
    static String body(ClassModel c, String name) {
        var out = new StringBuilder();
        for (var m : c.methods()) if (m.methodName().equalsString(name)) {
            out.append(m.methodType()).append('\n'); m.code().ifPresent(k -> k.forEach(e -> { if (e instanceof Instruction i) out.append(i instanceof java.lang.classfile.instruction.BranchInstruction x ? x.opcode().toString() : i instanceof java.lang.classfile.instruction.LookupSwitchInstruction || i instanceof java.lang.classfile.instruction.TableSwitchInstruction ? "switch" : i.toString()).append('\n'); }));
        }
        return out.toString();
    }

    // ---------------------------------------------------------------- index

    static void index(Path out, List<String> inputs) throws Exception {
        try (var w = new BufferedWriter(new OutputStreamWriter(Files.newOutputStream(out), StandardCharsets.UTF_8))) {
            for (String in : inputs) {
                if (in.startsWith("jdk:")) {
                    FileSystem jrt = FileSystems.getFileSystem(URI.create("jrt:/"));
                    for (String mod : in.substring(4).split(",")) {
                        try (var s = Files.walk(jrt.getPath("modules", mod))) {
                            for (Path p : (Iterable<Path>) s::iterator)
                                if (p.toString().endsWith(".class")) {
                                    String n = p.toString();
                                    if (n.contains("/java/") || n.contains("/javax/")) one(Files.readAllBytes(p), w);
                                }
                        }
                    }
                } else if (Files.isDirectory(Path.of(in))) {
                    try (var s = Files.walk(Path.of(in))) {
                        for (Path p : (Iterable<Path>) s::iterator)
                            if (p.toString().endsWith(".class")) one(Files.readAllBytes(p), w);
                    }
                } else {
                    try (var z = new ZipFile(in)) {
                        for (var e : Collections.list(z.entries())) {
                            String n = e.getName();
                            if (!n.endsWith(".class") || n.startsWith("META-INF/") || n.endsWith("-info.class")) continue;
                            one(z.getInputStream(e).readAllBytes(), w);
                        }
                    }
                }
            }
        }
    }

    static String clean(String s) { return s.replace('\t', ' ').replace('\n', ' ').replace('\r', ' '); }

    static void one(byte[] b, BufferedWriter w) throws IOException {
        ClassModel c;
        try { c = ClassFile.of().parse(b); } catch (RuntimeException e) { return; }
        String name = c.thisClass().asInternalName();
        int flags = c.flags().flagsMask();
        // Inner classes keep their real access in the InnerClasses attribute.
        var inner = c.findAttribute(Attributes.innerClasses());
        if (inner.isPresent())
            for (var i : inner.get().classes())
                if (i.innerClass().asInternalName().equals(name)) {
                    if (i.innerName().isEmpty()) return; // anonymous
                    flags = i.flagsMask() | (flags & 0x0020);
                }
        if ((flags & SYNTHETIC) != 0) return;
        boolean record = c.findAttribute(Attributes.record()).isPresent();
        String sig = c.findAttribute(Attributes.signature()).map(x -> x.signature().stringValue()).orElseGet(() -> {
            var sb = new StringBuilder();
            sb.append('L').append(c.superclass().map(s -> s.asInternalName()).orElse("java/lang/Object")).append(';');
            for (var i : c.interfaces()) sb.append('L').append(i.asInternalName()).append(';');
            return sb.toString();
        });
        w.write("C\t" + name + "\t" + flags + "\t" + (record ? 1 : 0) + "\t" + sig + "\n");
        for (var f : c.fields()) {
            int fl = f.flags().flagsMask();
            if ((fl & SYNTHETIC) != 0) continue;
            String s = f.findAttribute(Attributes.signature()).map(x -> x.signature().stringValue()).orElse(f.fieldType().stringValue());
            w.write("F\t" + f.fieldName().stringValue() + "\t" + fl + "\t" + s + "\n");
        }
        for (var m : c.methods()) {
            int fl = m.flags().flagsMask();
            String mn = m.methodName().stringValue();
            if ((fl & SYNTHETIC) != 0 || mn.equals("<clinit>")) continue;
            String d = m.methodType().stringValue();
            String s = m.findAttribute(Attributes.signature()).map(x -> x.signature().stringValue()).orElse(d);
            String names = paramNames(m, d, (fl & 8) != 0);
            String thr = m.findAttribute(Attributes.exceptions()).map(x -> {
                var sj = new StringJoiner(",");
                for (var e : x.exceptions()) sj.add(e.asInternalName());
                return sj.toString();
            }).orElse("");
            w.write("M\t" + mn + "\t" + fl + "\t" + d + "\t" + s + "\t" + names + "\t" + thr + "\t" + defaults(m) + "\n");
        }
    }

    static String paramNames(MethodModel m, String d, boolean isStatic) {
        MethodTypeDesc t = MethodTypeDesc.ofDescriptor(d);
        int n = t.parameterCount();
        if (n == 0) return "";
        String[] r = new String[n];
        var mp = m.findAttribute(Attributes.methodParameters());
        if (mp.isPresent() && mp.get().parameters().size() == n) {
            int i = 0;
            for (var p : mp.get().parameters()) r[i++] = p.name().map(x -> x.stringValue()).orElse(null);
        } else if (m.code().isPresent()) {
            int[] slot = new int[n];
            int s = isStatic ? 0 : 1;
            for (int i = 0; i < n; i++) {
                slot[i] = s;
                String pd = t.parameterType(i).descriptorString();
                s += pd.equals("J") || pd.equals("D") ? 2 : 1;
            }
            var lvt = m.code().get().findAttribute(Attributes.localVariableTable());
            if (lvt.isPresent())
                for (var v : lvt.get().localVariables())
                    for (int i = 0; i < n; i++) if (v.slot() == slot[i] && v.startPc() == 0) r[i] = v.name().stringValue();
        }
        var sj = new StringJoiner(",");
        for (int i = 0; i < n; i++) sj.add(r[i] == null || r[i].contains(",") ? "arg" + i : r[i]);
        return sj.toString();
    }

    /** Reads Pythonite's own @Opt("default") parameter annotations. */
    static String defaults(MethodModel m) {
        var pa = m.findAttribute(Attributes.runtimeInvisibleParameterAnnotations());
        if (pa.isEmpty()) return "";
        var out = new StringJoiner("\u0001");
        boolean any = false;
        for (var list : pa.get().parameterAnnotations()) {
            String v = "\u0002";
            for (var an : list)
                if (an.className().stringValue().endsWith("/Opt;"))
                    for (var el : an.elements())
                        if (el.value() instanceof AnnotationValue.OfString s) { v = clean(s.stringValue()); any = true; }
            out.add(v);
        }
        return any ? out.toString() : "";
    }

    // ---------------------------------------------------------------- widen

    static class Rules {
        final Map<String, List<String>> inject = new HashMap<>();
        final Map<String, Set<String>> cls = new HashMap<>(), field = new HashMap<>(), method = new HashMap<>();
        Rules(List<String> lines) {
            for (String l : lines) {
                String[] t = l.replaceAll("#.*", "").trim().split("\\s+");
                if (t.length < 3) continue;
                String kind = t[0].replace("transitive-", "");
                if (kind.equals("inject-interface")) {
                    // generic parameters look like pkg/Iface<...>; javac only needs the raw interface
                    inject.computeIfAbsent(t[1], k -> new ArrayList<>()).add(t[2].replaceAll("<.*", ""));
                    cls.computeIfAbsent(t[1], k -> new HashSet<>()).add("touch");
                    continue;
                }
                if (!kind.equals("accessible") && !kind.equals("extendable") && !kind.equals("mutable")) continue;
                if (t[1].equals("class")) cls.computeIfAbsent(t[2], k -> new HashSet<>()).add(kind);
                else if (t.length >= 5) {
                    var m = t[1].equals("method") ? method : field;
                    m.computeIfAbsent(t[2] + " " + t[3] + " " + t[4], k -> new HashSet<>()).add(kind);
                    cls.computeIfAbsent(t[2], k -> new HashSet<>()).add(kind.equals("mutable") ? "touch" : kind);
                }
            }
        }
        boolean touches(String n) { return cls.containsKey(n); }
        static int apply(int f, Set<String> k, boolean member) {
            if (k == null) return f;
            if (k.contains("accessible")) f = (f & ~(PRIVATE | PROTECTED)) | PUBLIC;
            if (k.contains("extendable")) f = ((f & PUBLIC) != 0 ? f : (f & ~PRIVATE) | (member ? PROTECTED : PUBLIC)) & ~FINAL;
            if (k.contains("mutable")) f &= ~FINAL;
            return f;
        }
    }

    static byte[] widen(byte[] b, Rules r) {
        var cf = ClassFile.of(ClassFile.DebugElementsOption.PASS_DEBUG);
        ClassModel c = cf.parse(b);
        String me = c.thisClass().asInternalName();
        return cf.transformClass(c, (cb, e) -> {
            switch (e) {
                case AccessFlags f -> cb.withFlags(Rules.apply(f.flagsMask(), r.cls.get(me), false));
                case Interfaces in when r.inject.containsKey(me) -> {
                    var l = new ArrayList<ClassDesc>();
                    for (var i : in.interfaces()) l.add(i.asSymbol());
                    for (var i : r.inject.get(me)) l.add(ClassDesc.ofInternalName(i));
                    cb.withInterfaceSymbols(l);
                }
                case SignatureAttribute sa when r.inject.containsKey(me) -> {
                    var sb = new StringBuilder(sa.signature().stringValue());
                    for (var i : r.inject.get(me)) sb.append('L').append(i).append(';');
                    cb.with(SignatureAttribute.of(ClassSignature.parseFrom(sb.toString())));
                }
                case FieldModel f -> {
                    var k = r.field.get(me + " " + f.fieldName().stringValue() + " " + f.fieldType().stringValue());
                    if (k == null) cb.with(f);
                    else cb.transformField(f, (fb, x) -> {
                        if (x instanceof AccessFlags fl) fb.withFlags(Rules.apply(fl.flagsMask(), k, true)); else fb.with(x);
                    });
                }
                case MethodModel m -> {
                    var k = r.method.get(me + " " + m.methodName().stringValue() + " " + m.methodType().stringValue());
                    if (k == null) cb.with(m);
                    else cb.transformMethod(m, (mb, x) -> {
                        if (x instanceof AccessFlags fl) mb.withFlags(Rules.apply(fl.flagsMask(), k, true)); else mb.with(x);
                    });
                }
                case InnerClassesAttribute ic -> cb.with(InnerClassesAttribute.of(ic.classes().stream().map(i ->
                    InnerClassInfo.of(i.innerClass(), i.outerClass(), i.innerName(),
                        Rules.apply(i.flagsMask(), r.cls.get(i.innerClass().asInternalName()), false))).toList()));
                default -> cb.with(e);
            }
        });
    }

    static void widenJar(Path in, Path out, List<String> lines) throws IOException {
        Rules r = new Rules(lines);
        try (var z = new ZipFile(in.toFile()); var o = new ZipOutputStream(new BufferedOutputStream(Files.newOutputStream(out)))) {
            o.setLevel(1);
            for (var e : Collections.list(z.entries())) {
                String n = e.getName();
                if (!n.endsWith(".class")) continue;
                byte[] b = z.getInputStream(e).readAllBytes();
                String cn = n.substring(0, n.length() - 6);
                if (r.touches(cn) || cn.indexOf('$') < 0 || r.touches(cn.substring(0, cn.indexOf('$')))) b = touchesAny(cn, r) ? widen(b, r) : b;
                o.putNextEntry(new ZipEntry(n));
                o.write(b);
            }
        }
    }

    static boolean touchesAny(String cn, Rules r) {
        if (r.touches(cn)) return true;
        for (String k : r.cls.keySet()) if (k.startsWith(cn + "$")) return true;
        return false;
    }

    // ---------------------------------------------------------------- build

    /** Args file: key=value lines. cp, src (list file), out, widener, lines (map file). */
    static int build(Path args) throws Exception {
        var p = new HashMap<String, String>();
        for (String l : Files.readAllLines(args)) { int i = l.indexOf('='); if (i > 0) p.put(l.substring(0, i), l.substring(i + 1)); }
        Path out = Path.of(p.get("out"));
        String cp = p.get("cp");
        Path wd = Path.of(p.get("widened"));
        List<String> rules = Files.readAllLines(Path.of(p.get("widener")));
        if (rules.size() > 1) {
            Rules r = new Rules(rules);
            for (String jar : cp.split(File.pathSeparator)) {
                if (!jar.endsWith(".jar")) continue;
                try (var z = new ZipFile(jar)) {
                    for (String c : r.cls.keySet()) {
                        String c0 = c;
                        while (true) { // an inner class also needs its outer class rewritten
                            var e = z.getEntry(c0 + ".class");
                            if (e != null) {
                                Path t = wd.resolve(c0 + ".class");
                                Files.createDirectories(t.getParent());
                                Files.write(t, widen(z.getInputStream(e).readAllBytes(), r));
                            }
                            int i = c0.lastIndexOf('$');
                            if (i < 0) break;
                            c0 = c0.substring(0, i);
                        }
                    }
                }
            }
            cp = wd + File.pathSeparator + cp;
        }
        JavaCompiler jc = ToolProvider.getSystemJavaCompiler();
        var diags = new DiagnosticCollector<JavaFileObject>();
        try (var fm = jc.getStandardFileManager(diags, null, StandardCharsets.UTF_8)) {
            var srcs = new ArrayList<Path>();
            for (String s : Files.readAllLines(Path.of(p.get("src")))) if (!s.isBlank()) srcs.add(Path.of(s));
            var opts = List.of("-d", out.toString(), "-cp", cp, "-sourcepath", p.get("sourcepath"), "-g", "-proc:none", "-nowarn", "-implicit:class", "-parameters", "-Xmaxerrs", "50");
            boolean ok = jc.getTask(null, fm, diags, opts, null, fm.getJavaFileObjectsFromPaths(srcs)).call();
            for (var d : diags.getDiagnostics())
                if (d.getKind() == Diagnostic.Kind.ERROR)
                    System.out.println("ERR\t" + (d.getSource() == null ? "" : Path.of(d.getSource().toUri())) + "\t" + d.getLineNumber() + "\t" + clean(d.getMessage(Locale.ENGLISH)));
            if (!ok) return 1;
        }
        var urls = new ArrayList<java.net.URL>();
        urls.add(out.toUri().toURL());
        for (String j : cp.split(File.pathSeparator)) urls.add(Path.of(j).toUri().toURL());
        try (var loader = new java.net.URLClassLoader(urls.toArray(new java.net.URL[0]))) { remap(out, Path.of(p.get("lines")), loader); }
        return 0;
    }

    /** Map file: "S <java file name> <python file>" then "<java line> <python line>" pairs. */
    static void remap(Path out, Path map, ClassLoader loader) throws IOException {
        var files = new HashMap<String, String>();
        var lines = new HashMap<String, TreeMap<Integer, Integer>>();
        TreeMap<Integer, Integer> cur = null;
        for (String l : Files.readAllLines(map)) {
            String[] t = l.split("\t");
            if (t[0].equals("S")) { files.put(t[1], t[2]); lines.put(t[1], cur = new TreeMap<>()); }
            else cur.put(Integer.parseInt(t[0]), Integer.parseInt(t[1]));
        }
        var cf = ClassFile.of(ClassFile.ClassHierarchyResolverOption.of(ClassHierarchyResolver.ofResourceParsing(loader).orElse(ClassHierarchyResolver.defaultResolver()).cached()));
        try (var s = Files.walk(out)) {
            for (Path f : (Iterable<Path>) s::iterator) {
                if (!f.toString().endsWith(".class")) continue;
                ClassModel c = cf.parse(Files.readAllBytes(f));
                var sf = c.findAttribute(Attributes.sourceFile());
                if (sf.isEmpty()) continue;
                String cn = c.thisClass().asInternalName();   // the package makes the file name unique
                String k = cn.substring(0, cn.lastIndexOf('/') + 1) + sf.get().sourceFile().stringValue();
                if (!files.containsKey(k)) continue;
                String py = files.get(k);
                var m = lines.get(k);
                CodeTransform ct = (b, e) -> {
                    if (e instanceof LineNumber ln) {
                        var x = m.floorEntry(ln.line());
                        b.lineNumber(x == null ? 1 : x.getValue());
                    } else b.with(e);
                };
                ClassTransform t = ClassTransform.transformingMethodBodies(ct).andThen((b, e) -> {
                    if (e instanceof SourceFileAttribute) b.with(SourceFileAttribute.of(py)); else b.with(e);
                });
                Files.write(f, cf.transformClass(c, t));
            }
        }
    }
}
