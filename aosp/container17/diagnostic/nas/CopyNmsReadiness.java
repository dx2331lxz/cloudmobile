// JDK 25 host tool. Copy only the guarded readiness method into the pinned r2 class.
import java.lang.classfile.ClassFile;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class CopyNmsReadiness {
    private static final String SHA256 =
            "2554b317aba996d343f6c7d8e82fd0d7ac5aa59475eab694203130ef594fdaae";

    private static boolean target(MethodModel method) {
        return method.methodName().equalsString("prepareNativeDaemon")
                && method.methodType().equalsString("()V");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("Expected original, compiled and new class paths");
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        if (!SHA256.equals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input)))) {
            throw new IllegalArgumentException("Unexpected r2 NetworkManagementService");
        }
        var cf = ClassFile.of();
        var original = cf.parse(input);
        var compiled = cf.parse(Files.readAllBytes(Path.of(args[1])));
        if (!compiled.thisClass().asSymbol().equals(original.thisClass().asSymbol())) {
            throw new IllegalArgumentException("Unexpected compiled class");
        }
        var candidates = compiled.methods().stream().filter(CopyNmsReadiness::target).toList();
        if (candidates.size() != 1) throw new IllegalArgumentException("Expected one compiled readiness method");
        var code = candidates.getFirst().code().orElseThrow();
        int[] count = {0};
        byte[] result = cf.transformClass(original, (builder, element) -> {
            if (element instanceof MethodModel method && target(method)) {
                count[0]++;
                builder.transformMethod(method, (body, part) -> body.with(part instanceof CodeModel ? code : part));
            } else {
                builder.with(element);
            }
        });
        if (count[0] != 1) throw new IllegalStateException("Expected one original readiness method");
        Files.write(Path.of(args[2]), result, StandardOpenOption.CREATE_NEW);
    }
}
