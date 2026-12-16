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
import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_String;

public final class GuardEarlyDropBox {
    private static final String SHA256 =
            "044453cbb1444cbbe208f94782cc65d8fa377caa997419112f148eef78924ddc";
    private static final ClassDesc AMS = ClassDesc.of("com.android.server.am.ActivityManagerService");
    private static final ClassDesc CONTEXT = ClassDesc.of("android.content.Context");
    private static final ClassDesc DROPBOX = ClassDesc.of("android.os.DropBoxManager");
    private static final ClassDesc HELPER = ClassDesc.of("com.android.server.am.NasDropBox");

    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("Expected original and new class paths");
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(input);
        if (!SHA256.equals(HexFormat.of().formatHex(digest))) {
            throw new IllegalArgumentException("Unexpected r2 ActivityManagerService");
        }

        // Other lookups in this method use DisplayManager and KeyguardManager.
        // Preserve the existing exception handler, null check and reporting code.
        var cf = ClassFile.of();
        int[] matches = {0};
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
                    } else {
                        code.with(element);
                    }
                    if (element instanceof Instruction) {
                        dropBoxClass[0] = element instanceof ConstantInstruction c
                                && DROPBOX.equals(c.constantValue());
                    }
                }));
        if (matches[0] != 1) throw new IllegalStateException("Expected one DropBox lookup");
        Files.write(Path.of(args[1]), result, StandardOpenOption.CREATE_NEW);
    }
}
