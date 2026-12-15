/* Compiled only into the temporary, isolated r2 diagnostic JAR. */
package com.android.server;

import android.os.Build;
import android.os.Process;
import android.util.Log;
import java.io.File;

final class OfflineMapRuntime {
    private OfflineMapRuntime() {}

    static void check() {
        if (Process.myUid() != 1000 || !"userdebug".equals(Build.TYPE)
                || !new File("/.dockerenv").exists() || new File("/sys/fs/bpf/netd_shared").exists()) {
            throw new IllegalStateException("Expected isolated userdebug SystemServer");
        }
    }

    static void report(String name, boolean first) {
        Log.i("CM17Maps", "TestBpfMap " + name + (first ? " new" : " shared"));
    }
}
