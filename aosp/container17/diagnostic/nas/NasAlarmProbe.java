package com.android.server.alarm;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Binder;
import android.os.Handler;
import android.os.SystemClock;
import android.util.Slog;

public final class NasAlarmProbe {
    private static final String TAG = "CM17Check";
    private static final String ACTION = "com.android.server.alarm.CM17_LOCAL_TEST";
    private static boolean requested;

    // Only compiled into the disposable fixture. Never log the value returned by the service.
    public static void readCompleted(int result, int userId) {
        if (userId == 0 && result == com.android.internal.widget.LockPatternUtils.CREDENTIAL_TYPE_NONE
                && android.os.UserHandle.isApp(Binder.getCallingUid())) {
            Slog.i(TAG, "blank user read complete pid=" + Binder.getCallingPid()
                    + " uid=" + Binder.getCallingUid());
        }
    }

    static void afterDispatch(Context ctx, Handler handler, boolean nativeDriver) {
        if (requested || nativeDriver) return;
        requested = true;
        if (!"userdebug".equals(android.os.Build.TYPE) || android.os.Process.myUid() != 1000
                || !new java.io.File("/.dockerenv").exists()
                || !new java.io.File("/system/etc/init/cm17-offline-dns.rc").isFile()) {
            throw new IllegalStateException("Missing isolated NAS fixture");
        }
        handler.post(() -> {
            AlarmManager alarms = ctx.getSystemService(AlarmManager.class);
            long start = SystemClock.elapsedRealtime();
            ctx.registerReceiver(new BroadcastReceiver() {
                @Override public void onReceive(Context c, Intent intent) {
                    if (!ACTION.equals(intent.getAction())) throw new IllegalStateException("action");
                    Slog.i(TAG, "received broadcast ms=" + (SystemClock.elapsedRealtime() - start));
                    c.unregisterReceiver(this);
                }
            }, new IntentFilter(ACTION), null, handler, Context.RECEIVER_NOT_EXPORTED);
            PendingIntent pi = PendingIntent.getBroadcast(ctx, 0,
                    new Intent(ACTION).setPackage(ctx.getPackageName()), PendingIntent.FLAG_IMMUTABLE);
            alarms.setExact(AlarmManager.ELAPSED_REALTIME, start + 1700, "CM17Listener",
                    () -> Slog.i(TAG, "received listener ms=" + (SystemClock.elapsedRealtime() - start)), handler);
            alarms.setExact(AlarmManager.ELAPSED_REALTIME, start + 3600, pi);
            Slog.i(TAG, "scheduled both after Handler dispatch");
        });
    }
}
