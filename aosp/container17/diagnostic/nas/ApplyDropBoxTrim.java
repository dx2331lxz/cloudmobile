// JDK 25 host tool for the pinned r2 services input.
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Set;

public final class ApplyDropBoxTrim {
    private static final String SHA256 =
            "373a657e5cfb8a8d0d734c03530414ab99ca049e5abf65b6adb4f9495eef89a8";
    private static final ClassDesc FLAGS = ClassDesc.of(
            "com.android.internal.hidden_from_bootclasspath.com.android.server.feature.flags.Flags");
    private static final Set<String> TRIM_CALLERS = Set.of("scheduleTrim(Z)V", "onBootPhase(I)V", "destroy()V");
    private static final String GUARD = "useR2TrimWorker";
    private static final MethodTypeDesc GUARD_TYPE =
            MethodTypeDesc.of(ConstantDescs.CD_boolean, ConstantDescs.CD_boolean);

    private static boolean isOriginalFlagCall(InvokeInstruction call) {
        return call.opcode() == Opcode.INVOKESTATIC && call.owner().asSymbol().equals(FLAGS)
                && call.name().equalsString("optimizeDropboxDbTrim") && call.type().equalsString("()Z");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("Expected original, guard and output class paths");
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        if (!SHA256.equals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input)))) {
            throw new IllegalArgumentException("Unexpected r2 DropBoxManagerService");
        }
        var classFile = ClassFile.of();
        var original = classFile.parse(input);
        var compiledGuard = classFile.parse(Files.readAllBytes(Path.of(args[1])));
        if (!compiledGuard.thisClass().asSymbol().equals(ClassDesc.of("DropBoxTrimGuard"))) {
            throw new IllegalArgumentException("Expected the offline trim guard");
        }
        var guards = compiledGuard.methods().stream().filter(method -> method.methodName().equalsString(GUARD)
                && method.methodTypeSymbol().equals(GUARD_TYPE)
                && (method.flags().flagsMask() & ClassFile.ACC_STATIC) != 0).toList();
        if (guards.size() != 1) throw new IllegalArgumentException("Expected one static trim guard");
        CodeModel guard = guards.getFirst().code().orElseThrow();
        var owner = original.thisClass().asSymbol();
        var patched = new HashSet<String>();
        ClassTransform adaptCallers = (builder, element) -> {
            if (!(element instanceof MethodModel method)) {
                builder.with(element);
                return;
            }
            String signature = method.methodName().stringValue() + method.methodType().stringValue();
            if (!TRIM_CALLERS.contains(signature)) {
                builder.with(element);
                return;
            }
            builder.transformMethod(method, (mb, part) -> {
                if (!(part instanceof CodeModel code)) {
                    mb.with(part);
                    return;
                }
                mb.transformCode(code, (cb, op) -> {
                    cb.with(op);
                    if (op instanceof InvokeInstruction call && isOriginalFlagCall(call)) {
                        if (!patched.add(signature)) throw new IllegalArgumentException("Duplicate flag call " + signature);
                        cb.invokestatic(owner, GUARD, GUARD_TYPE);
                    }
                });
            });
        };
        var addGuard = ClassTransform.endHandler(builder -> builder.withMethod(
                GUARD, GUARD_TYPE, ClassFile.ACC_PRIVATE | ClassFile.ACC_STATIC, method -> method.with(guard)));
        byte[] output = classFile.transformClass(original, adaptCallers.andThen(addGuard));
        if (!patched.equals(TRIM_CALLERS)) throw new IllegalArgumentException("Missing trim call " + patched);
        Files.write(Path.of(args[2]), output, StandardOpenOption.CREATE_NEW);
    }
}
