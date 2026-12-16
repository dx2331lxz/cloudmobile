"""Host JVM comparison of the early system_server WTF path and NasDropBox."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent / "container17/diagnostic/nas/NasDropBox.java"
MAIN = "com.android.server.am.DropBoxChecks"

STUBS = {
    "android.content.Context": """
public abstract class Context {
    public static final String DROPBOX_SERVICE = "dropbox";
    public abstract <T> T getSystemService(Class<T> type);
}""",
    "android.os.DropBoxManager": "public class DropBoxManager {}",
    "android.os.IBinder": "public interface IBinder {}",
    "android.os.Process": """
public final class Process {
    public static final int SYSTEM_UID = 1000;
    public static int uid = 1000, pid = 3412;
    public static boolean readUid, readPid;
    public static int myUid() { readUid = true; return uid; }
    public static int myPid() { readPid = true; return pid; }
}""",
    "android.system.Os": """
public final class Os {
    public static int parent = 2987;
    public static boolean readParent;
    public static int getppid() { readParent = true; return parent; }
}""",
    "android.os.SystemProperties": """
public final class SystemProperties {
    public static final java.util.Map<String, String> values = new java.util.HashMap<>();
    public static String get(String key) { return get(key, ""); }
    public static String get(String key, String fallback) {
        String value = values.get(key);
        return value == null || value.isEmpty() ? fallback : new String(value);
    }
}""",
    "android.os.ServiceManager": """
public final class ServiceManager {
    public static IBinder checkService(String name) {
        return com.android.server.am.DropBoxChecks.probe(name);
    }
}""",
    "android.util.Slog": """
public final class Slog {
    public static int w(String tag, String message) {
        com.android.server.am.DropBoxChecks.warning(tag, message);
        return 0;
    }
}""",
}

CHECKS = r'''
import android.content.Context;
import android.os.DropBoxManager;
import android.os.IBinder;
import android.os.Process;
import android.os.SystemProperties;
import android.system.Os;
import java.util.Locale;
import java.util.Map;

public final class DropBoxChecks {
    static final String EVENT = new String("wtf"), SERVER = new String("system_server");
    static final String PIN = "ro.cm17.boot_server";
    static final Map<String, String> props = SystemProperties.values;
    // P = checkService, C = original Context lookup, W = Slog.w.
    static final StringBuilder calls = new StringBuilder();
    static IBinder published;
    static RuntimeException probeFailure;

    public static IBinder probe(String name) {
        calls.append('P');
        assert Process.readUid && Process.readPid && Os.readParent : "probe before live identity checks";
        assert Context.DROPBOX_SERVICE.equals(name) : name;
        if (probeFailure != null) throw probeFailure;
        return published;
    }

    public static void warning(String tag, String message) {
        calls.append('W');
        assert tag != null && !tag.isBlank() && message != null && !message.isBlank();
        assert (tag + " " + message).toLowerCase(Locale.ROOT).contains("dropbox") : message;
    }

    static final class Registry extends Context {
        Class<?> requested;
        Object result;
        RuntimeException failure;
        boolean reportMissing;
        int pending, reports;

        @Override public <T> T getSystemService(Class<T> type) {
            calls.append('C');
            requested = type;
            if (failure != null) throw failure;
            if (reportMissing) {
                assert type == DropBoxManager.class;
                // A missing system service queues another WTF for the next handler turn.
                reports++;
                pending++;
            }
            return result == null ? null : type.cast(result);
        }
    }

    static void expect(String order) {
        assert order.contentEquals(calls) : "expected " + order + ", saw " + calls + " " + props;
        calls.setLength(0);
        Process.readUid = Process.readPid = Os.readParent = false;
    }

    static DropBoxManager early(Registry context) {
        return NasDropBox.lookup(context, DropBoxManager.class, false, EVENT, SERVER);
    }

    static void recursion(boolean stock) {
        Registry context = new Registry();
        context.reportMissing = true;
        context.pending = 1;
        int handled = 0;
        final int limit = 8;
        while (context.pending > 0 && handled < limit) {
            context.pending--;
            handled++;
            DropBoxManager result = stock ? context.getSystemService(DropBoxManager.class) : early(context);
            assert result == null;
        }
        if (stock) {
            assert handled == limit && context.reports == limit && context.pending == 1;
            expect("C".repeat(limit));
        } else {
            assert handled == 1 && context.reports == 0 && context.pending == 0;
            expect("PW");
        }
    }

    static <T> void original(Class<T> type, T result, boolean ready, String event, String process, String order) {
        Registry context = new Registry();
        context.result = result;
        T actual = NasDropBox.lookup(context, type, ready, event, process);
        expect(order);
        assert context.requested == type && actual == result;
    }

    static void bypass() {
        original(DropBoxManager.class, new DropBoxManager(), false, EVENT, SERVER, "C");
    }

    static void arguments() {
        original(DropBoxManager.class, new DropBoxManager(), true, EVENT, SERVER, "C");
        for (String event : new String[]{null, "", "WTF", "wtf ", "wtf_extra", "crash", "anr"}) {
            original(DropBoxManager.class, new DropBoxManager(), false, event, SERVER, "C");
        }
        for (String process : new String[]{null, "", "system", "System_server", "system_server:other",
                                          "system_server ", "com.android.systemui"}) {
            original(DropBoxManager.class, new DropBoxManager(), false, EVENT, process, "C");
        }
        class Other extends DropBoxManager {}
        original(Other.class, new Other(), false, EVENT, SERVER, "C");
        original(Object.class, new Object(), false, EVENT, SERVER, "C");
        original(null, null, false, EVENT, SERVER, "C");
    }

    static void reject(String key, String... values) {
        String saved = props.get(key);
        for (String value : values) {
            if (value == null) props.remove(key); else props.put(key, value);
            bypass();
        }
        if (saved == null) props.remove(key); else props.put(key, saved);
    }

    static void identity() {
        recursion(false);
        for (int uid : new int[]{0, 999, 1001, 2000, 10000, 101000}) {
            Process.uid = uid;
            bypass();
        }
        Process.uid = 1000;
        reject("ro.product.name", null, "", "cloudmobile_x86_64_extra", "cloudmobile_x86");
        reject("ro.build.type", null, "", "user", "eng", "userdebug ");
        for (String key : new String[]{"ro.cm17.offline_system_server", "ro.cm17.blank_ce"}) {
            reject(key, null, "", "0", "01", "true", "1 ");
        }
        for (String key : new String[]{"sys.boot_completed", "dev.bootcomplete"}) {
            reject(key, "0", "1", "true", " ");
            props.put(key, "");
        }
        props.put("sys.boot_completed", "1");
        reject("dev.bootcomplete", "1", "0");
        props.put("sys.boot_completed", "");
        reject(PIN, null, "", "3412", "3412:2987", "3412:2987:", "3412:2987:1:", "3412:2987:1:2",
               "3413:2987:1", "3412:2988:1", "2987:3412:1", "03412:2987:1", "3412:02987:1",
               "3412:2987:0", "3412:2987:01", "3412:2987:+1", "3412:2987:-1", "3412:2987:1.0",
               "3412:2987: 1", "3412:2987:1 ", "3412:2987:1\n", "3412:2987:1x", "3412:2987:\u0661");
        props.put(PIN, "3412:2987:1");
        recursion(false);
        Process.pid = 4731;
        bypass();
        props.put(PIN, "4731:2987:4294967297");
        recursion(false);
        Os.parent = 4001;
        bypass();
        props.put(PIN, "4731:4001:4294967297");
        recursion(false);
    }

    static void sameFailure(RuntimeException expected, Runnable call, String order) {
        try {
            call.run();
            throw new AssertionError("lost exception");
        } catch (RuntimeException actual) {
            assert actual == expected : actual;
        }
        expect(order);
    }

    static void publication() {
        recursion(false);
        Registry context = new Registry();
        context.failure = new IllegalStateException("registry");
        probeFailure = new SecurityException("checkService");
        sameFailure(probeFailure, () -> early(context), "P");
        sameFailure(context.failure, () -> NasDropBox.lookup(context, DropBoxManager.class,
                    true, EVENT, SERVER), "C");
        probeFailure = null;
        published = new IBinder() {};
        original(DropBoxManager.class, new DropBoxManager(), false, EVENT, SERVER, "PC");
        original(DropBoxManager.class, null, false, EVENT, SERVER, "PC");
        sameFailure(context.failure, () -> early(context), "PC");
        original(DropBoxManager.class, new DropBoxManager(), true, EVENT, SERVER, "C");
        published = null;
        recursion(false);
    }

    public static void main(String[] args) {
        if (!DropBoxChecks.class.desiredAssertionStatus()) throw new AssertionError("Run with -ea");
        props.put("ro.product.name", "cloudmobile_x86_64");
        props.put("ro.build.type", "userdebug");
        props.put("ro.cm17.offline_system_server", "1");
        props.put("ro.cm17.blank_ce", "1");
        props.put(PIN, "3412:2987:95763");
        switch (args[0]) {
            case "recursion" -> { recursion(true); recursion(false); }
            case "arguments" -> arguments();
            case "identity" -> identity();
            case "publication" -> publication();
            default -> throw new AssertionError(args[0]);
        }
    }
}
'''


class NasDropBoxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = os.environ.get("JAVA_HOME")
        if not home:
            compiler = shutil.which("javac")
            if not compiler:
                raise unittest.SkipTest("DropBox comparisons require a host JDK 17 or newer")
            # macOS ships a javac launcher even on machines with no registered JDK.
            if sys.platform == "darwin" and compiler == "/usr/bin/javac":
                if subprocess.run(["/usr/libexec/java_home"], capture_output=True).returncode:
                    raise unittest.SkipTest("Set JAVA_HOME to a local JDK 17 or newer")
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        sources = [SOURCE]
        for name, body in {**STUBS, MAIN: CHECKS}.items():
            package, _, simple = name.rpartition(".")
            path = cls.work / (simple + ".java")
            path.write_text(f"package {package};\n{body}\n", encoding="utf-8")
            sources.append(path)
        javac = Path(home) / "bin/javac" if home else "javac"
        cls.java = Path(home) / "bin/java" if home else "java"
        subprocess.run([javac, "--release", "17", "-encoding", "UTF-8", "-proc:none",
                        "-classpath", ".", "-d", ".", *sources], cwd=cls.work, check=True)

    def run_checks(self, scenario):
        subprocess.run([self.java, "-ea", "-cp", ".", MAIN, scenario], cwd=self.work, check=True)

    def test_missing_dropbox_stops_repeated_wtf_reports(self):
        self.run_checks("recursion")

    def test_only_early_system_server_wtf_for_exact_class(self):
        self.run_checks("arguments")

    def test_live_process_pin_product_and_boot_phase(self):
        self.run_checks("identity")

    def test_publication_results_and_exceptions(self):
        self.run_checks("publication")
