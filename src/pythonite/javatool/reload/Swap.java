package pythonite.reload;

import java.lang.classfile.*;
import java.lang.classfile.instruction.*;
import java.lang.constant.*;
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.reflect.AccessFlag;
import java.nio.file.*;
import java.util.*;

/**
 * Puts new code into a running mod. Java can change what a method does, but can't add one. So the new version of
 * every file is loaded as a class of its own (Common_r1), which can have anything, and the functions of the class
 * the game started with are changed to call it. The variables stay those of the first class.
 */
final class Swap {
    /** What can't be done without starting the game again. */
    static final class Restart extends Exception {
        Restart(String why) { super(why); }
    }

    private static boolean isModule(String name) {
        return name.endsWith("/Common") || name.endsWith("/Client");
    }

    /** started: the classes the game started with. fresh: the new build. Both are folders of .class files. */
    static void swap(Path started, Path fresh, List<String> names, int round) throws Exception {
        var inst = (Instrumentation) System.getProperties().get("pythonite.instrumentation");
        if (inst == null) throw new Restart("the game was not started with `pythonite run`");
        ClassLoader loader = Swap.class.getClassLoader();
        var cf = ClassFile.of(ClassFile.ClassHierarchyResolverOption.of(
                ClassHierarchyResolver.ofResourceParsing(loader).orElse(ClassHierarchyResolver.ofClassLoading(loader))));

        Map<String, String> renamed = new HashMap<>();
        for (String n : names) if (isModule(n)) renamed.put(n, n + "_r" + round);

        Map<String, byte[]> next = new LinkedHashMap<>();
        for (String n : names) next.put(n, repoint(cf, Files.readAllBytes(fresh.resolve(n + ".class")), renamed));

        List<ClassDefinition> changes = new ArrayList<>();
        List<String> added = new ArrayList<>();
        for (String n : names) {
            Path old = started.resolve(n + ".class");
            if (!Files.exists(old)) {
                if (!isModule(n)) added.add(n);
            } else if (isModule(n)) {
                changes.add(new ClassDefinition(load(loader, n), forward(cf, Files.readAllBytes(old), next.get(n), n, renamed)));
            } else {
                changes.add(new ClassDefinition(load(loader, n), next.get(n)));
            }
        }
        if (!added.isEmpty()) throw new Restart("there is a new class, " + simple(added.get(0)));

        // new classes first: nothing calls them until the old ones change, all at once.
        // The game runs the mod from a folder, so it finds a class as soon as its file is there.
        for (String n : renamed.keySet()) {
            Path to = started.resolve(renamed.get(n) + ".class");
            Files.createDirectories(to.getParent());
            Files.write(to, next.get(n));
        }
        try {
            inst.redefineClasses(changes.toArray(ClassDefinition[]::new));
        } catch (UnsupportedOperationException e) {
            System.out.println("[Pythonite] " + e.getMessage() + " in " + changes.stream().map(c -> c.getDefinitionClass().getName()).toList());
            throw new Restart("a class got or lost a method or a variable");
        }
    }

    private static Class<?> load(ClassLoader loader, String name) throws ClassNotFoundException {
        return Class.forName(name.replace('/', '.'), false, loader);
    }

    private static String simple(String name) {
        return name.substring(name.lastIndexOf('/') + 1);
    }

    private static String internal(ClassDesc d) {
        String s = d.descriptorString();
        return s.startsWith("L") ? s.substring(1, s.length() - 1) : s;
    }

    private static ClassDesc desc(String internal) {
        return ClassDesc.ofDescriptor("L" + internal + ";");
    }

    /** Calls to the functions of any file go to its new class. A new class is also renamed, and opened up. */
    private static byte[] repoint(ClassFile cf, byte[] bytes, Map<String, String> renamed) {
        var model = cf.parse(bytes);
        String name = model.thisClass().asInternalName();
        CodeTransform calls = (code, e) -> {
            if (e instanceof InvokeInstruction i && i.opcode() == Opcode.INVOKESTATIC && renamed.containsKey(i.owner().asInternalName())) {
                code.invokestatic(desc(renamed.get(i.owner().asInternalName())), i.name().stringValue(), i.typeSymbol(), i.isInterface());
            } else if (e instanceof InvokeDynamicInstruction d) {
                var args = d.bootstrapArgs().stream().map(a -> handle(a, renamed)).toArray(ConstantDesc[]::new);
                code.invokedynamic(DynamicCallSiteDesc.of(d.bootstrapMethod(), d.name().stringValue(), d.typeSymbol(), args));
            } else {
                code.with(e);
            }
        };
        boolean module = renamed.containsKey(name);
        return cf.transformClass(model, desc(renamed.getOrDefault(name, name)), (cls, e) -> {
            if (e instanceof MethodModel m) {
                cls.transformMethod(m, (method, me) -> {
                    if (me instanceof CodeModel c) method.transformCode(c, calls);
                    else if (me instanceof AccessFlags f && module) method.withFlags((f.flagsMask() & ~(ClassFile.ACC_PRIVATE | ClassFile.ACC_PROTECTED)) | ClassFile.ACC_PUBLIC);
                    else method.with(me);
                });
            } else {
                cls.with(e);
            }
        });
    }

    private static ConstantDesc handle(ConstantDesc a, Map<String, String> renamed) {
        if (a instanceof DirectMethodHandleDesc h && h.kind() == DirectMethodHandleDesc.Kind.STATIC && renamed.containsKey(internal(h.owner()))) {
            return MethodHandleDesc.ofMethod(h.kind(), desc(renamed.get(internal(h.owner()))), h.methodName(), MethodTypeDesc.ofDescriptor(h.lookupDescriptor()));
        }
        return a;
    }

    private static boolean isFunction(MethodModel m) {
        String n = m.methodName().stringValue();
        return m.flags().has(AccessFlag.STATIC) && !n.equals("init") && !n.startsWith("<") && !n.startsWith("lambda$");
    }

    /** The class the game started with, with each function calling the new one. */
    private static byte[] forward(ClassFile cf, byte[] started, byte[] fresh, String name, Map<String, String> renamed) throws Restart {
        Set<String> now = new HashSet<>();
        for (var m : cf.parse(fresh).methods()) if (isFunction(m)) now.add(m.methodName().stringValue() + m.methodType().stringValue());
        var model = cf.parse(started);

        // what runs when the game starts is not run again, so what it calls has to be there as before
        for (var m : model.methods()) {
            String n = m.methodName().stringValue();
            if (!n.equals("init") && !n.startsWith("lambda$")) continue;
            for (var e : m.code().map(CodeModel::elementList).orElse(List.of())) {
                if (e instanceof InvokeInstruction i && i.opcode() == Opcode.INVOKESTATIC && i.owner().asInternalName().equals(name)
                        && !i.name().equalsString("init") && !i.name().stringValue().startsWith("lambda$")
                        && !now.contains(i.name().stringValue() + i.type().stringValue())) {
                    throw new Restart("`" + i.name().stringValue() + "` was removed or has different parameters");
                }
            }
        }

        ClassDesc target = desc(renamed.get(name));
        return cf.transformClass(model, (cls, e) -> {
            if (e instanceof MethodModel m && isFunction(m) && now.contains(m.methodName().stringValue() + m.methodType().stringValue())) {
                cls.withMethodBody(m.methodName(), m.methodType(), m.flags().flagsMask(), code -> {
                    var type = m.methodTypeSymbol();
                    for (int i = 0; i < type.parameterCount(); i++) code.loadLocal(TypeKind.from(type.parameterType(i)), code.parameterSlot(i));
                    code.invokestatic(target, m.methodName().stringValue(), type).return_(TypeKind.from(type.returnType()));
                });
            } else {
                cls.with(e);
            }
        });
    }
}
