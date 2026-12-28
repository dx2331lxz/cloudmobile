import android.os.Process;
import android.os.SystemProperties;

/** Opt into r2's existing trim worker inside the blank offline desktop fixture. */
final class DropBoxTrimGuard {
    private DropBoxTrimGuard() {}

    static boolean useR2TrimWorker(boolean original) {
        return original || (Process.myUid() == Process.SYSTEM_UID
                && "userdebug".equals(SystemProperties.get("ro.build.type"))
                && "cloudmobile_x86_64".equals(SystemProperties.get("ro.product.name"))
                && "1".equals(SystemProperties.get("ro.init.mnt_ns.count"))
                && "1".equals(SystemProperties.get("ro.cm17.offline_system_server"))
                && "1".equals(SystemProperties.get("ro.cm17.blank_ce")));
    }
}
