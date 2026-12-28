// JDK 25 host tool. Add one method while preserving the installed r2 helper.
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.constant.ClassDesc;
import java.lang.reflect.AccessFlag;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class CopyDropBoxCrashReport {
    private static final String SHA256 =
            "9ed7f677e60543d5a6a4485f35e80d40bb50686417c7531e5cd54c2e3b1fa347";
    private static final ClassDesc HELPER = ClassDesc.of("com.android.server.am.NasDropBox");

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException("Expected installed, compiled and new helper class paths");
        }
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        if (!SHA256.equals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input)))) {
            throw new IllegalArgumentException("Unexpected installed r2 NasDropBox helper");
        }
        var cf = ClassFile.of();
        var installed = cf.parse(input);
        var compiled = cf.parse(Files.readAllBytes(Path.of(args[1])));
        if (!HELPER.equals(compiled.thisClass().asSymbol())
                || installed.majorVersion() != compiled.majorVersion()) {
            throw new IllegalArgumentException("Unexpected compiled NasDropBox helper");
        }
        var candidates = compiled.methods().stream()
                .filter(method -> method.methodName().equalsString("startCrashReport")
                        && method.methodType().equalsString("(Ljava/lang/Thread;Ljava/lang/String;I)V"))
                .toList();
        if (candidates.size() != 1 || !candidates.getFirst().flags().has(AccessFlag.STATIC)
                || candidates.getFirst().code().isEmpty()) {
            throw new IllegalArgumentException("Expected one compiled crash report method");
        }
        byte[] result = cf.transformClass(installed,
                ClassTransform.endHandler(builder -> builder.with(candidates.getFirst())));
        Files.write(Path.of(args[2]), result, StandardOpenOption.CREATE_NEW);
    }
}
