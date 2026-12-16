package com.android.server.am;

import android.content.Context;
import android.os.DropBoxManager;
import android.os.Process;
import android.os.ServiceManager;
import android.os.SystemProperties;
import android.system.Os;
import android.util.Slog;

/** Only linked into the offline r2 services copy, at the original DropBox lookup. */
final class NasDropBox {
    private static boolean earlyFixture() {
        if (Process.myUid() != 1000
                || !"cloudmobile_x86_64".equals(SystemProperties.get("ro.product.name"))
                || !"userdebug".equals(SystemProperties.get("ro.build.type"))
                || !"1".equals(SystemProperties.get("ro.cm17.offline_system_server"))
                || !"1".equals(SystemProperties.get("ro.cm17.blank_ce"))
                || !SystemProperties.get("sys.boot_completed").isEmpty()
                || !SystemProperties.get("dev.bootcomplete").isEmpty()) {
            return false;
        }
        String pin = SystemProperties.get("ro.cm17.boot_server");
        String prefix = Process.myPid() + ":" + Os.getppid() + ":";
        return pin.startsWith(prefix) && pin.substring(prefix.length()).matches("[1-9][0-9]*");
    }

    static <T> T lookup(Context context, Class<T> type, boolean ready, String event, String process) {
        // The original WTF is already logged. A missing service in SystemServiceRegistry
        // would schedule another WTF on the same handler before DropBox can start.
        if (!ready && type == DropBoxManager.class && "wtf".equals(event)
                && "system_server".equals(process) && earlyFixture()
                && ServiceManager.checkService(Context.DROPBOX_SERVICE) == null) {
            Slog.w("CM17DropBox", "Early system_server WTF, DropBox is not published");
            return null;
        }
        return context.getSystemService(type);
    }
}
