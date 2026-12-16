package com.android.cloudmobile.diagnostic;

import android.graphics.Rect;
import android.os.SystemProperties;
import android.system.Os;
import android.view.SurfaceControl;

import java.io.File;
import java.io.IOException;

/** Foreground tool for the disposable, pre-Zygote NAS fixture only. */
public final class NasLayerProbe {
    private static final int BASE_Z = 0x40000001; // r2 bootanimation uses 0x40000000.

    private static void checkFixture() {
        if (Os.getuid() != 1000 || Os.getgid() != 1000 || !new File("/.dockerenv").exists()
                || !"cloudmobile_x86_64".equals(SystemProperties.get("ro.product.name"))
                || !"userdebug".equals(SystemProperties.get("ro.build.type"))
                || !"pastel".equals(SystemProperties.get("ro.hardware.vulkan"))
                || !"angle".equals(SystemProperties.get("ro.hardware.egl"))
                || !"1".equals(SystemProperties.get("ro.cm17.blank_ce"))
                || !"1".equals(SystemProperties.get("ro.cm17.offline_system_server"))
                || !"running".equals(SystemProperties.get("init.svc.bootanim"))
                || !SystemProperties.get("sys.boot_completed").isEmpty()
                || !SystemProperties.get("dev.bootcomplete").isEmpty()) {
            throw new IllegalStateException("Expected the isolated NAS boot animation");
        }
        for (String name : new String[]{"zygote", "zygote_secondary"}) {
            String state = SystemProperties.get("init.svc." + name);
            if (!state.isEmpty() && !"stopped".equals(state)) {
                throw new IllegalStateException("Unexpected Zygote state");
            }
        }
    }

    private static SurfaceControl layer(String name) {
        return new SurfaceControl.Builder().setName("CM17Layer-" + name)
                .setColorLayer().setHidden(true).build();
    }

    private static void capture(String name) throws IOException {
        System.out.println(name);
        System.out.flush();
        if (System.in.read() != '\n') throw new IOException("Capture interrupted");
        checkFixture();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 0) throw new IllegalArgumentException();
        checkFixture();
        SurfaceControl base = layer("base");
        try (SurfaceControl.Transaction t = new SurfaceControl.Transaction()) {
            // Keep the animation running underneath a stable background for the comparison.
            t.setLayerStack(base, 0).setLayer(base, BASE_Z).setCrop(base, new Rect(0, 0, 720, 1280))
                    .setColor(base, new float[]{0, 0, 0}).show(base).apply(true);
            capture("before");
            SurfaceControl patch = layer("patch");
            try {
                t.setLayerStack(patch, 0).setLayer(patch, BASE_Z + 1)
                        .setCrop(patch, new Rect(0, 0, 64, 32)).setPosition(patch, 137, 241)
                        .setColor(patch, new float[]{1, 0, 0}).show(patch).apply(true);
                capture("red");
                t.setColor(patch, new float[]{0, 1, 0}).apply(true);
                capture("green");
            } finally {
                t.remove(patch).apply(true);
            }
            capture("after");
        } finally {
            try (SurfaceControl.Transaction cleanup = new SurfaceControl.Transaction()) {
                cleanup.remove(base).apply(true);
            }
        }
    }
}
