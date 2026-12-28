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
    "android.os.Handler": """
public final class Handler {
    public boolean accepting = true;
    public OutOfMemoryError allocationFailure;
    public RuntimeException dispatchFailure;
    public Runnable queued;
    public java.util.concurrent.ExecutorService executor;
    public java.util.concurrent.Future<?> completion;
    public int posts;
    public boolean post(Runnable request) {
        posts++;
        if (allocationFailure != null) throw allocationFailure;
        if (dispatchFailure != null) throw dispatchFailure;
        if (!accepting) return false;
        if (queued != null) throw new AssertionError("queued twice");
        queued = request;
        if (executor != null) completion = executor.submit(request);
        return true;
    }
}
""",
    "com.android.internal.os.BackgroundThread": """
public final class BackgroundThread {
    public static final android.os.Handler handler = new android.os.Handler();
    public static int lookups;
    public static android.os.Handler getHandler() {
        lookups++;
        return handler;
    }
}
""",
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
    public static RuntimeException readFailure;
    public static String get(String key) { return get(key, ""); }
    public static String get(String key, String fallback) {
        if (readFailure != null) throw readFailure;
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
    public static Throwable crashWarning;
    public static RuntimeException logFailure;
    public static OutOfMemoryError logAllocationFailure;
    public static int w(String tag, String message) {
        com.android.server.am.DropBoxChecks.warning(tag, message);
        return 0;
    }
    public static int w(String tag, String message, Throwable failure) {
        if (!tag.equals("CM17DropBox")) throw new AssertionError(tag);
        crashWarning = failure;
        if (logFailure != null) throw logFailure;
        if (logAllocationFailure != null) throw logAllocationFailure;
        return 0;
    }
}""",
}

TRIM_CHECKS = r'''
import android.os.Process;
import android.os.SystemProperties;
import java.util.List;

public final class DropBoxTrimChecks {
    public static void main(String[] args) {
        var keys = List.of("ro.build.type", "ro.product.name", "ro.init.mnt_ns.count",
                "ro.cm17.offline_system_server", "ro.cm17.blank_ce");
        var valid = List.of("userdebug", "cloudmobile_x86_64", "1", "1", "1");
        var invalid = List.of("user", "another_product", "2", "0", "0");
        for (int mask = 0; mask < (1 << keys.size()); ++mask) {
            for (int i = 0; i < keys.size(); ++i) {
                SystemProperties.values.put(keys.get(i), (mask & (1 << i)) == 0 ? valid.get(i) : invalid.get(i));
            }
            for (int uid : new int[]{0, 1000, 1073, 10000}) {
                Process.uid = uid;
                assert DropBoxTrimGuard.useR2TrimWorker(true) : "stock true was overridden";
                assert DropBoxTrimGuard.useR2TrimWorker(false) == (mask == 0 && uid == 1000)
                        : "offline selection for uid=" + uid + " mask=" + mask;
            }
        }
        Process.uid = 1000;
        for (int i = 0; i < keys.size(); ++i) SystemProperties.values.put(keys.get(i), valid.get(i));
        for (int i = 0; i < keys.size(); ++i) {
            SystemProperties.values.remove(keys.get(i));
            assert !DropBoxTrimGuard.useR2TrimWorker(false) : keys.get(i);
            SystemProperties.values.put(keys.get(i), valid.get(i));
        }
    }
}
'''

CHECKS = r'''
import android.content.Context;
import android.os.DropBoxManager;
import android.os.IBinder;
import android.os.Process;
import android.os.SystemProperties;
import android.system.Os;
import android.util.Slog;
import com.android.internal.os.BackgroundThread;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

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

    static final class ReportWorker extends Thread {
        final Error startFailure;
        int starts, writes;
        ReportWorker(Error failure) { startFailure = failure; }
        @Override public synchronized void start() {
            starts++;
            if (startFailure != null) throw startFailure;
        }
        @Override public void run() { writes++; }
    }

    static final OutOfMemoryError AGAIN = new OutOfMemoryError(
            "pthread_create (1040KB stack) failed: Try again");

    static void sameStartFailure(Error expected, String event, int pid) {
        ReportWorker worker = new ReportWorker(expected);
        try {
            NasDropBox.startCrashReport(worker, event, pid);
            throw new AssertionError("lost original start failure");
        } catch (Error actual) {
            assert actual == expected : actual;
        }
        assert worker.starts == 1 && worker.writes == 0;
    }

    static void crashQueue() {
        var handler = BackgroundThread.handler;
        ReportWorker normal = new ReportWorker(null);
        NasDropBox.startCrashReport(normal, "crash", 20123);
        assert normal.starts == 1 && normal.writes == 0;
        assert BackgroundThread.lookups == 0 && Slog.crashWarning == null;

        ReportWorker worker = new ReportWorker(AGAIN);
        NasDropBox.startCrashReport(worker, "crash", 20123);
        assert worker.starts == 1 && worker.writes == 0;
        assert handler.posts == 1 && handler.queued == worker;
        assert BackgroundThread.lookups == 1 && Slog.crashWarning == AGAIN;
        handler.queued.run();
        assert worker.writes == 1;

        handler.queued = null;
        Slog.logFailure = new IllegalStateException("log unavailable");
        ReportWorker second = new ReportWorker(AGAIN);
        NasDropBox.startCrashReport(second, "crash", 20123);
        assert second.starts == 1 && second.writes == 0;
        assert handler.posts == 2 && handler.queued == second && Slog.crashWarning == AGAIN;
    }

    static void crashCompletion() throws Exception {
        // Model the existing handler thread. No real DropBox data or Android filesystem.
        var handler = BackgroundThread.handler;
        var executor = Executors.newSingleThreadExecutor();
        var release = new CountDownLatch(1);
        Path marker = Path.of("synthetic-report");
        try {
            Thread background = executor.submit(Thread::currentThread).get(5, TimeUnit.SECONDS);
            assert background != Thread.currentThread();
            handler.executor = executor;
            var worker = new Thread() {
                int starts, writes;
                @Override public synchronized void start() {
                    starts++;
                    throw AGAIN;
                }
                @Override public void run() {
                    assert Thread.currentThread() == background : "wrong report thread";
                    try {
                        if (!release.await(5, TimeUnit.SECONDS)) throw new AssertionError("blocked caller");
                        Files.writeString(marker, "complete", StandardOpenOption.CREATE_NEW);
                        writes++;
                    } catch (Exception failure) {
                        throw new AssertionError(failure);
                    }
                }
            };
            NasDropBox.startCrashReport(worker, "crash", 20123);
            assert worker.starts == 1 && handler.posts == 1 && handler.queued == worker;
            assert handler.completion != null && !handler.completion.isDone() && !Files.exists(marker);
            release.countDown();
            handler.completion.get(5, TimeUnit.SECONDS);
            assert worker.writes == 1 && Files.readString(marker).equals("complete");
            handler.queued = null;
            Slog.logAllocationFailure = new OutOfMemoryError("log allocation");
            ReportWorker next = new ReportWorker(AGAIN);
            NasDropBox.startCrashReport(next, "crash", 20124);
            handler.completion.get(5, TimeUnit.SECONDS);
            assert handler.posts == 2 && handler.queued == next && worker.writes == 1;
            assert next.starts == 1 && next.writes == 1;
            assert executor.submit(Thread::currentThread).get(5, TimeUnit.SECONDS) == background;
        } finally {
            release.countDown();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) throw new AssertionError("thread leaked");
            Files.deleteIfExists(marker);
        }
    }

    static void crashRefusals() {
        sameStartFailure(AGAIN, "anr", 20123);
        sameStartFailure(AGAIN, null, 20123);
        sameStartFailure(AGAIN, "crash", Process.myPid());
        sameStartFailure(AGAIN, "crash", 0);
        sameStartFailure(AGAIN, "crash", -1);
        Process.uid++;
        sameStartFailure(AGAIN, "crash", 20123);
        Process.uid--;
        Process.pid++;
        sameStartFailure(AGAIN, "crash", 20123);
        Process.pid--;
        Os.parent++;
        sameStartFailure(AGAIN, "crash", 20123);
        Os.parent--;
        sameStartFailure(new OutOfMemoryError(AGAIN.getMessage() + " later"), "crash", 20123);
        sameStartFailure(new OutOfMemoryError("pthread_create (1040KB stack) failed: Out of memory"),
                "crash", 20123);
        sameStartFailure(new OutOfMemoryError(), "crash", 20123);
        for (String size : new String[]{"", "garbage", "0KB", "01KB", "1.2mB"}) {
            sameStartFailure(new OutOfMemoryError("pthread_create (" + size + " stack) failed: Try again"),
                    "crash", 20123);
        }
        sameStartFailure(new AssertionError("unexpected"), "crash", 20123);
        for (String key : new String[]{"ro.product.name", "ro.build.type", "ro.cm17.blank_ce",
                "ro.cm17.offline_system_server", PIN}) {
            String value = props.remove(key);
            sameStartFailure(AGAIN, "crash", 20123);
            props.put(key, value);
        }
        for (String key : new String[]{"sys.boot_completed", "dev.bootcomplete"}) {
            props.put(key, "1");
            sameStartFailure(AGAIN, "crash", 20123);
            props.remove(key);
        }
        SystemProperties.readFailure = new IllegalStateException("property read failed");
        sameStartFailure(AGAIN, "crash", 20123);
        SystemProperties.readFailure = null;
        assert BackgroundThread.lookups == 0 && Slog.crashWarning == null;
        assert BackgroundThread.handler.posts == 0 && BackgroundThread.handler.queued == null;
    }

    static void crashPostingFailure() {
        var handler = BackgroundThread.handler;
        handler.accepting = false;
        sameStartFailure(AGAIN, "crash", 20123);
        handler.accepting = true;
        handler.allocationFailure = new OutOfMemoryError("message allocation");
        sameStartFailure(AGAIN, "crash", 20123);
        handler.allocationFailure = null;
        handler.dispatchFailure = new IllegalStateException("handler shutting down");
        sameStartFailure(AGAIN, "crash", 20123);
        assert handler.posts == 3 && handler.queued == null && Slog.crashWarning == null;
    }

    public static void main(String[] args) throws Exception {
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
            case "crash-queue" -> crashQueue();
            case "crash-completion" -> crashCompletion();
            case "crash-refusals" -> crashRefusals();
            case "crash-posting-failure" -> crashPostingFailure();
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
        trim_checks = cls.work / "DropBoxTrimChecks.java"
        trim_checks.write_text(TRIM_CHECKS, encoding="utf-8")
        sources = [SOURCE, SOURCE.with_name("DropBoxTrimGuard.java"), trim_checks]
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
        subprocess.run([self.java, "-ea", "-cp", ".", MAIN, scenario], cwd=self.work,
                       check=True, timeout=30)

    def test_missing_dropbox_stops_repeated_wtf_reports(self):
        self.run_checks("recursion")

    def test_only_early_system_server_wtf_for_exact_class(self):
        self.run_checks("arguments")

    def test_live_process_pin_product_and_boot_phase(self):
        self.run_checks("identity")

    def test_publication_results_and_exceptions(self):
        self.run_checks("publication")

    def test_r2_trim_worker_selects_only_the_blank_offline_profile(self):
        subprocess.run([self.java, "-ea", "-cp", ".", "DropBoxTrimChecks"], cwd=self.work, check=True)

    def test_app_crash_report_reuses_existing_handler_after_thread_rejection(self):
        self.run_checks("crash-queue")

    def test_rejected_report_finishes_once_on_existing_background_thread(self):
        self.run_checks("crash-completion")

    def test_other_start_failures_keep_original_exception(self):
        self.run_checks("crash-refusals")

    def test_cannot_queue_crash_report_preserves_original_thread_failure(self):
        self.run_checks("crash-posting-failure")
