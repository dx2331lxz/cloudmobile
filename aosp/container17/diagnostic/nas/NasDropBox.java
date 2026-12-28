package com.android.server.am;

import android.content.Context;
import android.os.DropBoxManager;
import android.os.Process;
import android.os.ServiceManager;
import android.os.SystemProperties;
import android.system.Os;
import android.util.Slog;

import com.android.internal.os.BackgroundThread;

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

    static void startCrashReport(Thread worker, String event, int pid) {
        try {
            worker.start();
        } catch (OutOfMemoryError failure) {
            final boolean queued;
            try {
                // Match r2 ART's PrettySize and Bionic's EAGAIN text. The worker
                // has not executed when pthread_create returns this error.
                String detail = failure.getMessage();
                boolean eligible = "crash".equals(event) && pid > 0 && pid != Process.myPid()
                        && detail != null
                        && detail.matches("pthread_create \\([1-9][0-9]*(?:B|KB|MB|GB) stack\\) failed: Try again")
                        && earlyFixture();
                // AMS initializes BackgroundThread during construction. Leave the
                // original report I/O off the Binder thread.
                queued = eligible && BackgroundThread.getHandler().post(worker);
            } catch (RuntimeException | OutOfMemoryError dispatchFailure) {
                throw failure;
            }
            if (!queued) throw failure;
            try {
                Slog.w("CM17DropBox", "Queued the app crash report after thread creation failed", failure);
            } catch (RuntimeException | OutOfMemoryError logFailure) {
                // The handler owns the report after acceptance. A failed warning
                // must not trigger another dispatch or abort crash handling.
            }
        }
    }
}
