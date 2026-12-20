// JDK 25 host tool. Keep the original r2 class metadata and unrelated code.
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;

public final class CopyShortcutWait {
    private static final String SHA256 =
            "767c0bbe80b8796936a3ad7e396f40fc67d9e9c0391597c51e10195f641a576c";
    private static final Set<String> TARGETS = Set.of("waitForAllSavesLocked()Z",
            "saveBitmapLocked(Landroid/content/pm/ShortcutInfo;ILandroid/graphics/Bitmap$CompressFormat;I)V");

    private static String signature(MethodModel method) {
        return method.methodName().stringValue() + method.methodType().stringValue();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException("Expected original, compiled and new class paths");
        }
        byte[] input = Files.readAllBytes(Path.of(args[0]));
        if (!SHA256.equals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input)))) {
            throw new IllegalArgumentException("Unexpected r2 ShortcutBitmapSaver");
        }
        var classFile = ClassFile.of();
        var original = classFile.parse(input);
        var compiled = classFile.parse(Files.readAllBytes(Path.of(args[1])));
        if (!compiled.thisClass().asSymbol().equals(original.thisClass().asSymbol())
                || compiled.majorVersion() != original.majorVersion()) {
            throw new IllegalArgumentException("Unexpected compiled class");
        }

        Map<String, CodeModel> replacements = new HashMap<>();
        for (MethodModel candidate : compiled.methods()) {
            String key = signature(candidate);
            if (TARGETS.contains(key) && replacements.put(key, candidate.code().orElseThrow()) != null) {
                throw new IllegalArgumentException("Repeated candidate method " + key);
            }
        }
        var fields = compiled.fields().stream().filter(field -> field.fieldName().equalsString("mCm17BitmapQueued")
                && field.fieldType().equalsString("Z")).toList();
        var helpers = compiled.methods().stream()
                .filter(method -> signature(method).equals("isCm17BlankOffline()Z")).toList();
        if (!replacements.keySet().equals(TARGETS) || fields.size() != 1 || helpers.size() != 1) {
            throw new IllegalArgumentException("Missing shortcut wait changes");
        }

        ClassTransform copyWait = (builder, element) -> {
            if (element instanceof MethodModel method && TARGETS.contains(signature(method))) {
                CodeModel code = replacements.remove(signature(method));
                if (code == null) throw new IllegalArgumentException("Repeated original method");
                builder.transformMethod(method, (body, part) -> body.with(part instanceof CodeModel ? code : part));
            } else {
                builder.with(element);
            }
        };
        FieldModel field = fields.getFirst();
        MethodModel helper = helpers.getFirst();
        byte[] result = classFile.transformClass(original, copyWait.andThen(
                ClassTransform.endHandler(builder -> builder.with(field).with(helper))));
        if (!replacements.isEmpty()) throw new IllegalStateException("Missing original shortcut methods");
        Files.write(Path.of(args[2]), result, StandardOpenOption.CREATE_NEW);
    }
}
