// JDK 25 host tool for the pinned r2 offline services copy.
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.Instruction;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HexFormat;

import static java.lang.constant.ConstantDescs.CD_boolean;
import static java.lang.constant.ConstantDescs.CD_Class;
import static java.lang.constant.ConstantDescs.CD_int;
import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_String;
import static java.lang.constant.ConstantDescs.CD_void;

public final class GuardEarlyDropBox {
    private static final String SHA256 =
            "044453cbb1444cbbe208f94782cc65d8fa377caa997419112f148eef78924ddc";
    private static final ClassDesc AMS = ClassDesc.of("com.android.server.am.ActivityManagerService");
    private static final ClassDesc CONTEXT = ClassDesc.of("android.content.Context");
    private static final ClassDesc DROPBOX = ClassDesc.of("android.os.DropBoxManager");
    private static final ClassDesc HELPER = ClassDesc.of("com.android.server.am.NasDropBox");
    private static final ClassDesc PROCESS = ClassDesc.of("com.android.server.am.ProcessRecord");
    private static final ClassDesc THREAD = ClassDesc.of("java.lang.Thread");

    public static void main(String[] args) throws Exception {
        boolean crashFallback = args.length == 3 && args[2].equals("--crash-report-fallback");
        if (args.length != 2 && !crashFallback) {
            throw new IllegalArgumentException("Expected original and new class paths and optional "
                    + "--crash-report-fallback");
        }
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(input);
        if (!SHA256.equals(HexFormat.of().formatHex(digest))) {
            throw new IllegalArgumentException("Unexpected r2 ActivityManagerService");
        }

        // Other lookups in this method use DisplayManager and KeyguardManager.
        // Preserve the existing exception handler, null check and reporting code.
        var cf = ClassFile.of();
        int[] matches = {0, 0};
        boolean[] dropBoxClass = {false};
        var result = cf.transformClass(cf.parse(input), ClassTransform.transformingMethodBodies(
                method -> method.methodName().equalsString("addErrorToDropBox"),
                (code, element) -> {
                    if (dropBoxClass[0] && element instanceof InvokeInstruction call
                            && call.opcode() == Opcode.INVOKEVIRTUAL
                            && CONTEXT.equals(call.owner().asSymbol())
                            && call.name().equalsString("getSystemService")
                            && call.typeSymbol().equals(MethodTypeDesc.of(CD_Object, CD_Class))) {
                        // At this r2 call site slots 1 and 3 are eventType and processName.
                        code.aload(0).getfield(AMS, "mSystemReady", CD_boolean).aload(1).aload(3)
                                .invokestatic(HELPER, "lookup", MethodTypeDesc.of(CD_Object,
                                        CONTEXT, CD_Class, CD_boolean, CD_String, CD_String));
                        matches[0]++;
                    } else if (crashFallback && element instanceof InvokeInstruction call
                            && call.opcode() == Opcode.INVOKEVIRTUAL && THREAD.equals(call.owner().asSymbol())
                            && call.name().equalsString("start")
                            && call.typeSymbol().equals(MethodTypeDesc.of(CD_void))) {
                        // The only start call is in the async branch (process != null).
                        code.aload(1).aload(2).getfield(PROCESS, "mPid", CD_int)
                                .invokestatic(HELPER, "startCrashReport",
                                        MethodTypeDesc.of(CD_void, THREAD, CD_String, CD_int));
                        matches[1]++;
                    } else {
                        code.with(element);
                    }
                    if (element instanceof Instruction) {
                        dropBoxClass[0] = element instanceof ConstantInstruction c
                                && DROPBOX.equals(c.constantValue());
                    }
                }));
        if (matches[0] != 1) throw new IllegalStateException("Expected one DropBox lookup");
        if (crashFallback && matches[1] != 1) {
            throw new IllegalStateException("Expected one asynchronous DropBox worker start");
        }
        Files.write(Path.of(args[1]), result, StandardOpenOption.CREATE_NEW);
    }
}
