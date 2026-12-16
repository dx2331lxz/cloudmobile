// JDK 25 host tool for the disposable NAS test jar. The original return value stays on the stack.
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.Instruction;
import java.lang.classfile.Opcode;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.zip.ZipFile;

import static java.lang.constant.ConstantDescs.CD_int;
import static java.lang.constant.ConstantDescs.CD_void;

public class ObserveBlankRead {
    private static final String CLASS = "com/android/server/locksettings/LockSettingsService.class";
    private static final String SHA256 = "262dd1dfd8869a99211f00377f845f58c355ac7f3283669410111a6c3c700968";

    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("Expected original jar and new class path");
        byte[] input;
        try (var jar = new ZipFile(args[0])) {
            input = jar.getInputStream(jar.getEntry(CLASS)).readAllBytes();
        }
        var digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input));
        if (!digest.equals(SHA256)) throw new IllegalArgumentException("Unexpected r2 class");

        int[] count = {0};
        var cf = ClassFile.of();
        var result = cf.transformClass(cf.parse(input), ClassTransform.transformingMethodBodies(
                method -> method.methodName().equalsString("getCredentialType")
                        && method.methodType().equalsString("(I)I"),
                (code, element) -> {
                    if (element instanceof Instruction ins && ins.opcode() == Opcode.IRETURN) {
                        count[0]++;
                        code.dup().iload(1).invokestatic(
                                ClassDesc.of("com.android.server.alarm.NasAlarmProbe"),
                                "readCompleted", MethodTypeDesc.of(CD_void, CD_int, CD_int));
                    }
                    code.with(element);
                }));
        if (count[0] != 1) throw new IllegalStateException("Expected a single return");
        Files.write(Path.of(args[1]), result, StandardOpenOption.CREATE_NEW);
    }
}
