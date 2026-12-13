package dev.cloudmobile.probe;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;

public final class ProbeActivity extends Activity {
    private static native int multiply(int a, int b);

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        System.loadLibrary("armprobe");
        int result = multiply(6, 7);
        if (result != 42) throw new AssertionError("Wrong JNI result " + result);
        String message = "ARM64 JNI   6 × 7 = " + result;
        Log.i("CloudMobileProbe", message);
        TextView view = new TextView(this);
        view.setGravity(android.view.Gravity.CENTER);
        view.setTextSize(24);
        view.setText(message);
        setContentView(view);
    }
}
