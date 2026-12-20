"""Host JVM differential tests using the pinned private r2 NMS source.

Set CM17_NETWORK_READY_SOURCE to select an independently acquired r2 source.
Only literal filesystem paths are redirected into disposable local fixtures.
These tests exercise extracted Java methods with stubs, without Android or netd.
"""

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from container17.diagnostic import nas_network_ready


ROOT = Path(__file__).resolve().parents[1]
R2_SHA256 = "c31ff2a881dc1d9ee9ff9bb0760d523095e56ad5d13b4ea7b244aa9dba1bac9e"
PATHS = (
    "/.dockerenv",
    "/sys/fs/bpf/netd_shared",
    "/system/etc/init/cm17-offline-dns.rc",
    "/dev/socket/dnsproxyd",
    "/proc/self/net/dev",
    "/proc/self/stat",
)
MAIN = "NetworkReadyChecks"


def extract_method(source, signature):
    """Keep the original body, ignoring braces inside Java literals and comments."""
    if source.count(signature) != 1:
        raise AssertionError(f"Expected one r2 method {signature}")
    start = source.index(signature)
    opening = source.index("{", start + len(signature))
    tokens = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\n]*|/\*.*?\*/|[{}]""", re.S)
    depth = 0
    for token in tokens.finditer(source, opening):
        if token.group() == "{":
            depth += 1
        elif token.group() == "}":
            depth -= 1
            if depth == 0:
                return source[start:token.end()]
    raise AssertionError(f"Unterminated r2 method {signature}")


STUBS = {
    "android.os.Process": """
public final class Process {
    public static final int SYSTEM_UID = 1000;
    public static int uid = 1000, pid = 3412, reads;
    public static int myUid() { reads++; return uid; }
    public static int myPid() { reads++; return pid; }
}
""",
    "android.os.Build": """
public final class Build { public static String TYPE = "userdebug"; }
""",
    "android.system.Os": """
public final class Os {
    public static int parent = 2987, reads;
    public static int getppid() { reads++; return parent; }
}
""",
    "android.os.SystemProperties": """
public final class SystemProperties {
    public static final java.util.Map<String, String> values = new java.util.HashMap<>();
    public static int reads;
    public static String get(String key) {
        reads++;
        return values.getOrDefault(key, "");
    }
}
""",
    "android.os.RemoteException": """
public class RemoteException extends Exception {
    public RemoteException(String message) { super(message); }
}
""",
    "android.os.DeadObjectException": """
public class DeadObjectException extends RemoteException {
    public DeadObjectException(String message) { super(message); }
}
""",
    "android.os.ServiceSpecificException": """
public class ServiceSpecificException extends RuntimeException {
    public ServiceSpecificException(String message) { super(message); }
}
""",
}


PRELUDE = r'''
import android.os.Build;
import android.os.Process;
import android.os.RemoteException;
import android.os.ServiceSpecificException;
import android.os.SystemProperties;
import android.system.Os;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

class SparseBooleanArray {
    final TreeMap<Integer, Boolean> values = new TreeMap<>();
    int size() { return values.size(); }
    int keyAt(int index) { return new ArrayList<>(values.keySet()).get(index); }
    boolean valueAt(int index) { return values.get(keyAt(index)); }
    boolean get(int key) { return values.getOrDefault(key, false); }
    void put(int key, boolean value) { values.put(key, value); }
    @Override public String toString() { return values.toString(); }
}

class SparseIntArray {
    final TreeMap<Integer, Integer> values = new TreeMap<>();
    int size() { return values.size(); }
    int keyAt(int index) { return new ArrayList<>(values.keySet()).get(index); }
    int valueAt(int index) { return values.get(keyAt(index)); }
    void put(int key, int value) { values.put(key, value); }
    void clear() { values.clear(); }
    @Override public SparseIntArray clone() {
        SparseIntArray copy = new SparseIntArray();
        copy.values.putAll(values);
        return copy;
    }
    @Override public String toString() { return values.toString(); }
}

class Maps {
    static <K, V> HashMap<K, V> newHashMap() { return new HashMap<>(); }
}

class INetd {
    static final int FIREWALL_ALLOWLIST = 0, FIREWALL_DENYLIST = 1;
}

class Slog {
    static void d(String tag, String text) { throw new AssertionError("DBG must be false"); }
    static void w(String tag, String text, Throwable error) {
        FixtureService service = NetworkReadyChecks.active;
        NetworkReadyChecks.require(service != null, "warning outside invocation");
        NetworkReadyChecks.require(Thread.holdsLock(service.mQuotaLock), "warning lost quota lock");
        NetworkReadyChecks.require(!Thread.holdsLock(service.mRulesLock), "warning held rules lock");
        NetworkReadyChecks.require("NetworkManagement".equals(tag), "warning tag");
        NetworkReadyChecks.require(
                "Offline only: netd refused the default firewall type".equals(text), "warning text");
        service.warnings.add(error);
        service.hit("warning");
    }
}

abstract class FixtureService {
    static final String TAG = "NetworkManagement";
    static final boolean DBG = false;
    static final int FIREWALL_CHAIN_NONE = 0, FIREWALL_CHAIN_STANDBY = 1,
            FIREWALL_CHAIN_DOZABLE = 2, FIREWALL_CHAIN_POWERSAVE = 3,
            FIREWALL_CHAIN_RESTRICTED = 4, FIREWALL_CHAIN_LOW_POWER_STANDBY = 5,
            FIREWALL_CHAIN_BACKGROUND = 6, FIREWALL_CHAIN_METERED_ALLOW = 7,
            FIREWALL_CHAIN_METERED_DENY_USER = 8, FIREWALL_CHAIN_METERED_DENY_ADMIN = 9;
    static final String FIREWALL_CHAIN_NAME_BACKGROUND = "background",
            FIREWALL_CHAIN_NAME_METERED_ALLOW = "metered_allow",
            FIREWALL_CHAIN_NAME_METERED_DENY_USER = "metered_deny_user",
            FIREWALL_CHAIN_NAME_METERED_DENY_ADMIN = "metered_deny_admin";
    final Object mQuotaLock = new Object(), mRulesLock = new Object();
    final boolean mUseMeteredFirewallChains;
    HashMap<String, Long> mActiveQuotas = Maps.newHashMap(), mActiveAlerts = Maps.newHashMap();
    SparseBooleanArray mUidRejectOnMetered = new SparseBooleanArray(),
            mUidAllowOnMetered = new SparseBooleanArray(), mFirewallChainStates = new SparseBooleanArray();
    SparseIntArray mUidCleartextPolicy = new SparseIntArray();
    final SparseIntArray mUidFirewallRules = new SparseIntArray(),
            mUidFirewallStandbyRules = new SparseIntArray(), mUidFirewallDozableRules = new SparseIntArray(),
            mUidFirewallPowerSaveRules = new SparseIntArray(), mUidFirewallRestrictedRules = new SparseIntArray(),
            mUidFirewallLowPowerStandbyRules = new SparseIntArray(), mUidFirewallBackgroundRules = new SparseIntArray(),
            mUidMeteredFirewallAllowRules = new SparseIntArray(), mUidMeteredFirewallDenyUserRules = new SparseIntArray(),
            mUidMeteredFirewallDenyAdminRules = new SparseIntArray();
    boolean mStrictEnabled, mFirewallEnabled, mDataSaverMode, dropReplayedState;
    int callingUid = 1000, guardReads;
    final List<String> calls = new ArrayList<>();
    final List<Throwable> warnings = new ArrayList<>();
    final Map<String, Throwable> failures = new HashMap<>();
    final FakeNetd mNetdService = new FakeNetd();
    final Dependencies mDeps = new Dependencies();
    Throwable batteryFailure;

    FixtureService(boolean metered) {
        mUseMeteredFirewallChains = metered;
        // Match the pinned r2 constructor's two pre-enabled metered chains.
        if (metered) {
            mFirewallChainStates.put(FIREWALL_CHAIN_METERED_DENY_USER, true);
            mFirewallChainStates.put(FIREWALL_CHAIN_METERED_DENY_ADMIN, true);
        }
    }

    abstract void run();

    static void unchecked(Throwable error) {
        if (error instanceof RuntimeException runtime) throw runtime;
        if (error instanceof Error fatal) throw fatal;
        throw new AssertionError("unexpected checked stub failure", error);
    }

    void hit(String call) {
        calls.add(call);
        if (failures.containsKey(call)) unchecked(failures.get(call));
    }

    void startup(String call) {
        NetworkReadyChecks.require(mStrictEnabled, "dependency before strict initialization");
        NetworkReadyChecks.require(Thread.holdsLock(mQuotaLock), "dependency lost quota lock");
        hit(call);
    }

    final class Dependencies { int getCallingUid() { return callingUid; } }

    final class FakeNetd {
        Throwable failure;
        boolean targetStateEmpty;
        void firewallSetFirewallType(int type) throws RemoteException {
            startup("firewall:" + type);
            targetStateEmpty = !mFirewallEnabled && !mDataSaverMode && mActiveQuotas.size() == 0
                    && mActiveAlerts.size() == 0 && mUidCleartextPolicy.size() == 0
                    && mUidRejectOnMetered.size() == 0 && mUidAllowOnMetered.size() == 0;
            if (failure instanceof RemoteException remote) throw remote;
            if (failure != null) unchecked(failure);
        }
    }

    boolean setDataSaverModeEnabled(boolean enabled) {
        startup("data:" + enabled);
        mDataSaverMode = enabled;
        return true;
    }

    void setInterfaceQuota(String iface, long quota) {
        startup("quota:" + iface + ":" + quota);
        // Exercise the boundary where replay has consumed the original table.
        if (!dropReplayedState) mActiveQuotas.put(iface, quota);
    }

    void setInterfaceAlert(String iface, long alert) {
        startup("alert:" + iface + ":" + alert);
        if (!dropReplayedState) mActiveAlerts.put(iface, alert);
    }

    void setUidOnMeteredNetworkDenylist(int uid, boolean enabled) {
        startup("deny:" + uid + ":" + enabled);
        if (!dropReplayedState) mUidRejectOnMetered.put(uid, enabled);
    }

    void setUidOnMeteredNetworkAllowlist(int uid, boolean enabled) {
        startup("allow:" + uid + ":" + enabled);
        if (!dropReplayedState) mUidAllowOnMetered.put(uid, enabled);
    }

    void setUidCleartextNetworkPolicy(int uid, int policy) {
        startup("cleartext:" + uid + ":" + policy);
        if (!dropReplayedState) mUidCleartextPolicy.put(uid, policy);
    }

    SparseIntArray rulesFor(int chain) {
        return switch (chain) {
            case 0 -> mUidFirewallRules;
            case 1 -> mUidFirewallStandbyRules;
            case 2 -> mUidFirewallDozableRules;
            case 3 -> mUidFirewallPowerSaveRules;
            case 4 -> mUidFirewallRestrictedRules;
            case 5 -> mUidFirewallLowPowerStandbyRules;
            case 6 -> mUidFirewallBackgroundRules;
            case 7 -> mUidMeteredFirewallAllowRules;
            case 8 -> mUidMeteredFirewallDenyUserRules;
            case 9 -> mUidMeteredFirewallDenyAdminRules;
            default -> throw new AssertionError("unknown stub chain " + chain);
        };
    }

    SparseIntArray getUidFirewallRulesLR(int chain) {
        NetworkReadyChecks.require(Thread.holdsLock(mRulesLock), "sync lost rules lock");
        startup("sync:" + chain);
        return rulesFor(chain);
    }

    void setFirewallUidRuleLocked(int chain, int uid, int rule) {
        startup("rule:" + chain + ":" + uid + ":" + rule);
        rulesFor(chain).put(uid, rule);
    }

    void setFirewallChainEnabled(int chain, boolean enabled) {
        startup("enable:" + chain + ":" + enabled);
        mFirewallChainStates.put(chain, enabled);
    }

    BatteryStats getBatteryStats() {
        NetworkReadyChecks.require(!Thread.holdsLock(mQuotaLock), "battery lookup held quota lock");
        hit("battery:get");
        return new BatteryStats();
    }

    final class BatteryStats {
        void noteNetworkStatsEnabled() throws RemoteException {
            hit("battery:note");
            if (batteryFailure instanceof RemoteException remote) throw remote;
            if (batteryFailure != null) unchecked(batteryFailure);
        }
    }

    String state() {
        StringBuilder result = new StringBuilder();
        result.append(mStrictEnabled).append('/').append(mFirewallEnabled).append('/').append(mDataSaverMode)
                .append('/').append(mActiveQuotas).append('/').append(mActiveAlerts)
                .append('/').append(mUidRejectOnMetered).append('/').append(mUidAllowOnMetered)
                .append('/').append(mUidCleartextPolicy).append('/').append(mFirewallChainStates);
        for (int chain = 0; chain < 10; chain++) result.append('/').append(rulesFor(chain));
        return result.toString();
    }

    // The real r2 firewall setter, UID enforcement, chain getter and sync follow.
'''


CHECKS = r'''
public final class NetworkReadyChecks {
    static FixtureService active;
    static Path root;
    static int checks;
    static final String PIN = "ro.cm17.boot_server";
    static final String DEV = "/proc/self/net/dev", STAT = "/proc/self/stat";
    static final String NETWORK = "Inter-|   Receive | Transmit\n"
            + " face |bytes packets errs drop fifo frame compressed multicast|bytes packets\n"
            + "    lo: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n";

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static String fixturePath(String absolute) {
        require(absolute.startsWith("/") && !absolute.contains(".."), "unsafe fixture path");
        return root.resolve(absolute.substring(1)).toString();
    }

    static Path path(String absolute) { return Path.of(fixturePath(absolute)); }

    static void write(String absolute, String text) throws IOException {
        Path file = path(absolute);
        Files.createDirectories(file.getParent());
        Files.writeString(file, text);
    }

    static void stat(String start) throws IOException {
        String[] fields = new String[20];
        Arrays.fill(fields, "0");
        fields[0] = "S";
        fields[1] = "2987";
        fields[19] = start;
        // The final ')' must delimit a comm value containing spaces and ')'.
        write(STAT, "3412 (system ) server) " + String.join(" ", fields) + "\n");
    }

    static void reset() throws IOException {
        try (var paths = Files.walk(root)) {
            for (Path file : paths.sorted(Comparator.reverseOrder()).toList()) {
                if (!file.equals(root)) Files.delete(file);
            }
        }
        Process.uid = 1000;
        Process.pid = 3412;
        Os.parent = 2987;
        Build.TYPE = "userdebug";
        SystemProperties.values.clear();
        SystemProperties.values.put("ro.product.name", "cloudmobile_x86_64");
        SystemProperties.values.put("ro.cm17.offline_system_server", "1");
        SystemProperties.values.put("ro.cm17.blank_ce", "1");
        SystemProperties.values.put(PIN, "3412:2987:95763");
        write("/.dockerenv", "");
        write("/system/etc/init/cm17-offline-dns.rc", "fixture\n");
        // The production guard asks only for existence of the resolver endpoint.
        write("/dev/socket/dnsproxyd", "");
        write(DEV, NETWORK);
        stat("95763");
    }

    static FixtureService service(boolean candidate, boolean metered) {
        return candidate ? new CandidateService(metered) : new NativeService(metered);
    }

    static Throwable invoke(FixtureService service) {
        Process.reads = Os.reads = SystemProperties.reads = 0;
        active = service;
        try {
            service.run();
            return null;
        } catch (Throwable error) {
            return error;
        } finally {
            service.guardReads = Process.reads + Os.reads + SystemProperties.reads;
            active = null;
            require(!Thread.holdsLock(service.mQuotaLock) && !Thread.holdsLock(service.mRulesLock),
                    "monitor retained after invocation");
        }
    }

    static List<String> expected(boolean metered, boolean full, boolean warning) {
        List<String> calls = new ArrayList<>();
        calls.add("data:" + full);
        if (full) {
            calls.add("quota:lo:17");
            calls.add("alert:lo:7");
            if (!metered) {
                calls.add("deny:10021:true");
                calls.add("allow:10022:false");
            }
            calls.add("cleartext:10023:0");
        }
        calls.add("firewall:" + (full ? 0 : 1));
        if (warning) calls.add("warning");
        for (int chain = 0; chain < (metered ? 10 : 7); chain++) {
            calls.add("sync:" + chain);
            if (full) calls.add("rule:" + chain + ":" + (10100 + chain) + ":1");
        }
        if (full) for (int chain = 1; chain <= 6; chain++) calls.add("enable:" + chain + ":true");
        calls.add("battery:get");
        calls.add("battery:note");
        return calls;
    }

    static void order(FixtureService service, List<String> expected) {
        require(service.calls.equals(expected), "expected " + expected + ", got " + service.calls);
    }

    static void seed(FixtureService service, String state) {
        switch (state) {
            case "firewall" -> service.mFirewallEnabled = true;
            case "saver" -> service.mDataSaverMode = true;
            case "quota" -> service.mActiveQuotas.put("lo", 17L);
            case "alert" -> service.mActiveAlerts.put("lo", 7L);
            case "cleartext" -> service.mUidCleartextPolicy.put(10023, 0);
            case "deny" -> service.mUidRejectOnMetered.put(10021, true);
            case "denyFalse" -> service.mUidRejectOnMetered.put(10021, false);
            case "allow" -> service.mUidAllowOnMetered.put(10022, false);
            case "allowTrue" -> service.mUidAllowOnMetered.put(10022, true);
            default -> {
                if (state.startsWith("rule/")) {
                    service.rulesFor(Integer.parseInt(state.substring(5))).put(10024, 1);
                } else if (state.startsWith("chain/")) {
                    String[] fields = state.split("/");
                    service.mFirewallChainStates.put(Integer.parseInt(fields[1]), Boolean.parseBoolean(fields[2]));
                } else throw new AssertionError(state);
            }
        }
    }

    static void full(FixtureService service) {
        for (String state : new String[]{"firewall", "saver", "quota", "alert", "cleartext", "deny", "allow"}) {
            seed(service, state);
        }
        for (int chain = 0; chain < 10; chain++) service.rulesFor(chain).put(10100 + chain, 1);
        for (int chain = 1; chain <= 6; chain++) service.mFirewallChainStates.put(chain, true);
    }

    static void noContinuation(FixtureService service) {
        require(service.warnings.isEmpty(), "unexpected tolerated refusal");
        require(service.calls.stream().noneMatch(call -> call.startsWith("sync:")
                || call.startsWith("battery:")), "continued after rejection " + service.calls);
    }

    static void defaults() throws Exception {
        for (boolean metered : new boolean[]{false, true}) {
            reset();
            UnsupportedOperationException refusal = new UnsupportedOperationException("netd default");
            FixtureService nativeService = service(false, metered), candidate = service(true, metered);
            nativeService.mNetdService.failure = candidate.mNetdService.failure = refusal;
            require(invoke(nativeService) == refusal, "native refusal disappeared");
            order(nativeService, List.of("data:false", "firewall:1"));
            require(invoke(candidate) == null, "default adaptation failed " + candidate.calls);
            order(candidate, expected(metered, false, true));
            require(candidate.warnings.equals(List.of(refusal)), "warning lost original refusal");
            require(candidate.mStrictEnabled && !candidate.mFirewallEnabled, "changed firewall state");
            require(candidate.guardReads > 0 && nativeService.guardReads == 0, "guards were bypassed");
            checks++;
        }
        // Large kernel start times must not be narrowed to a Java int.
        reset();
        SystemProperties.values.put(PIN, "3412:2987:4294967297");
        stat("4294967297");
        FixtureService candidate = service(true, true);
        candidate.mNetdService.failure = new UnsupportedOperationException("large start time");
        require(invoke(candidate) == null, "large start time rejected");
        order(candidate, expected(true, false, true));
        checks++;
    }

    static void success() throws Exception {
        for (boolean metered : new boolean[]{false, true}) for (boolean populated : new boolean[]{false, true}) {
            reset();
            // Successful netd calls must not acquire offline-only preconditions.
            Process.uid = 0;
            Build.TYPE = "user";
            SystemProperties.values.clear();
            Files.delete(path(DEV));
            Files.delete(path("/.dockerenv"));
            write("/sys/fs/bpf/netd_shared", "present");
            FixtureService nativeService = service(false, metered), candidate = service(true, metered);
            if (populated) { full(nativeService); full(candidate); }
            require(invoke(nativeService) == null, "native success failed");
            require(invoke(candidate) == null, "candidate success failed");
            order(nativeService, expected(metered, populated, false));
            order(candidate, nativeService.calls);
            require(nativeService.state().equals(candidate.state()), "successful state differs");
            require(candidate.warnings.isEmpty() && candidate.guardReads == 0, "success entered offline handler");
            checks++;
        }
    }

    static void rejectedState(String state, boolean metered, boolean drain) {
        FixtureService nativeService = service(false, metered), candidate = service(true, metered);
        seed(nativeService, state);
        seed(candidate, state);
        nativeService.dropReplayedState = candidate.dropReplayedState = drain;
        UnsupportedOperationException refusal = new UnsupportedOperationException("nonempty " + state);
        nativeService.mNetdService.failure = candidate.mNetdService.failure = refusal;
        require(invoke(nativeService) == refusal, "native changed " + state);
        require(invoke(candidate) == refusal, "candidate tolerated " + state + " drain=" + drain);
        noContinuation(candidate);
        order(candidate, nativeService.calls);
        require(candidate.state().equals(nativeService.state()), "rejected state differs " + state);
        require(candidate.guardReads == 0, "nonempty state reached environment checks");
        if (drain) require(candidate.mNetdService.targetStateEmpty, "test did not consume " + state);
        checks++;
    }

    static void nonempty() throws Exception {
        reset();
        for (boolean metered : new boolean[]{false, true}) {
            for (String state : new String[]{"firewall", "saver", "quota", "alert", "cleartext",
                    "deny", "denyFalse", "allow", "allowTrue"}) rejectedState(state, metered, false);
            for (int chain = 0; chain < 10; chain++) rejectedState("rule/" + chain, metered, false);
            for (int chain : new int[]{0, 1, 2, 3, 4, 5, 6, 7, 42}) {
                rejectedState("chain/" + chain + "/true", metered, false);
                rejectedState("chain/" + chain + "/false", metered, false);
            }
            for (int chain : new int[]{8, 9}) {
                rejectedState("chain/" + chain + "/false", metered, false);
                if (!metered) rejectedState("chain/" + chain + "/true", false, false);
            }
        }
    }

    static void drained() throws Exception {
        reset();
        for (boolean metered : new boolean[]{false, true}) {
            for (String state : new String[]{"quota", "alert", "cleartext"}) rejectedState(state, metered, true);
        }
        // Only the legacy branch consumes these UID tables before the target call.
        for (String state : new String[]{"deny", "denyFalse", "allow", "allowTrue"}) {
            rejectedState(state, false, true);
        }
    }

    static final class SnapshotQuotas extends HashMap<String, Long> {
        final FixtureService owner;
        final List<Boolean> strict = new ArrayList<>(), locks = new ArrayList<>();
        SnapshotQuotas(FixtureService owner) { this.owner = owner; }
        @Override public boolean isEmpty() {
            strict.add(owner.mStrictEnabled);
            locks.add(Thread.holdsLock(owner.mQuotaLock) && Thread.holdsLock(owner.mRulesLock));
            return super.isEmpty();
        }
    }

    static void snapshot() throws Exception {
        reset();
        FixtureService candidate = service(true, true);
        SnapshotQuotas quotas = new SnapshotQuotas(candidate);
        candidate.mActiveQuotas = quotas;
        candidate.mNetdService.failure = new UnsupportedOperationException("snapshot");
        require(invoke(candidate) == null, "snapshot fixture failed");
        require(!quotas.strict.isEmpty() && !quotas.strict.get(0), "snapshot taken after strict transition");
        require(quotas.locks.get(0), "snapshot missing quota/rules locks");
        order(candidate, expected(true, false, true));
        checks++;
    }

    static void guard(Class<? extends Throwable> type, String message, boolean ioCause) {
        UnsupportedOperationException refusal = new UnsupportedOperationException("guard");
        FixtureService nativeService = service(false, true), candidate = service(true, true);
        nativeService.mNetdService.failure = candidate.mNetdService.failure = refusal;
        require(invoke(nativeService) == refusal, "guard changed native baseline");
        Throwable actual = invoke(candidate);
        require(actual != null && actual.getClass() == type, "wrong guard exception " + actual);
        if (type == UnsupportedOperationException.class) require(actual == refusal, "lost original refusal");
        else require(message.equals(actual.getMessage()), "wrong guard message " + actual);
        if (ioCause) require(actual.getCause() instanceof IOException, "lost guard I/O cause");
        noContinuation(candidate);
        order(candidate, nativeService.calls);
        checks++;
    }

    static void identity() throws Exception {
        for (int uid : new int[]{0, 999, 1001, 2000, 10000, 101000}) {
            reset(); Process.uid = uid;
            guard(IllegalStateException.class, "Expected isolated userdebug SystemServer", false);
        }
        for (String type : new String[]{null, "", "user", "eng", "userdebug "}) {
            reset(); Build.TYPE = type;
            guard(IllegalStateException.class, "Expected isolated userdebug SystemServer", false);
        }
        for (String key : new String[]{"ro.product.name", "ro.cm17.offline_system_server", "ro.cm17.blank_ce"}) {
            for (String value : new String[]{null, "", "0", "01", "true", "1 ", "cloudmobile_x86_64_extra"}) {
                reset();
                if (value == null) SystemProperties.values.remove(key);
                else SystemProperties.values.put(key, value);
                guard(UnsupportedOperationException.class, null, false);
            }
        }
        for (String pin : new String[]{"", "3412", "3412:2987", "3412:2987:", "3413:2987:95763",
                "3412:2988:95763", "03412:2987:95763", "3412:02987:95763", "3412:2987:0",
                "3412:2987:095763", "3412:2987:+95763", "3412:2987:-95763", "3412:2987:95763:1",
                "3412:2987:95763 ", "3412:2987:95763\n", "3412:2987:\u0661", "3412:2987:95764"}) {
            reset(); SystemProperties.values.put(PIN, pin);
            guard(UnsupportedOperationException.class, null, false);
        }
        reset(); Process.pid++;
        guard(UnsupportedOperationException.class, null, false);
        reset(); Os.parent++;
        guard(UnsupportedOperationException.class, null, false);
        reset(); SystemProperties.values.remove(PIN);
        guard(UnsupportedOperationException.class, null, false);
        reset(); write(STAT, "3412 (system_server) S 2987 0\n");
        guard(UnsupportedOperationException.class, null, false);
        reset(); Files.delete(path(STAT));
        guard(IllegalStateException.class, "Cannot confirm original SystemServer", true);
    }

    static void environment() throws Exception {
        reset(); Files.delete(path("/.dockerenv"));
        guard(IllegalStateException.class, "Expected isolated userdebug SystemServer", false);
        reset(); write("/sys/fs/bpf/netd_shared", "present");
        guard(IllegalStateException.class, "Expected isolated userdebug SystemServer", false);
        reset(); Files.createDirectories(path("/sys/fs/bpf/netd_shared"));
        guard(IllegalStateException.class, "Expected isolated userdebug SystemServer", false);
        for (String file : new String[]{"/system/etc/init/cm17-offline-dns.rc", "/dev/socket/dnsproxyd"}) {
            reset(); Files.delete(path(file));
            guard(IllegalStateException.class, "Missing offline test resolver", false);
        }
        reset(); Files.delete(path("/system/etc/init/cm17-offline-dns.rc"));
        Files.createDirectory(path("/system/etc/init/cm17-offline-dns.rc"));
        guard(IllegalStateException.class, "Missing offline test resolver", false);
        for (String network : new String[]{"", "Inter-|\n", "Inter-|\n face |\n",
                NETWORK.replace("Inter-|", "Inter |"), NETWORK.replace(" face |", "face |"),
                NETWORK.replace("lo:", "eth0:"), NETWORK + "eth0: 0\n", NETWORK + "lo: 0\n", NETWORK + "\n"}) {
            reset(); write(DEV, network);
            guard(IllegalStateException.class, "Expected only loopback in private test", false);
        }
        reset(); Files.delete(path(DEV));
        guard(IllegalStateException.class, "Cannot confirm isolated network", true);
    }

    static void otherExceptions() throws Exception {
        reset();
        for (Throwable failure : new Throwable[]{new SecurityException("permission"),
                new IllegalStateException("other netd failure"), new IllegalArgumentException("argument"),
                new NullPointerException("service absent"), new AssertionError("fatal"),
                new RemoteException("transport"), new android.os.DeadObjectException("Binder died"),
                new ServiceSpecificException("native errno")}) {
            for (boolean candidate : new boolean[]{false, true}) {
                FixtureService service = service(candidate, true);
                service.mNetdService.failure = failure;
                Throwable actual = invoke(service);
                if (failure instanceof RemoteException || failure instanceof ServiceSpecificException) {
                    require(actual instanceof IllegalStateException && actual.getCause() == failure,
                            "changed r2 transport/native wrapper " + actual);
                } else require(actual == failure, "hidden/replaced non-target exception " + actual);
                noContinuation(service);
                order(service, List.of("data:false", "firewall:1"));
                require(service.guardReads == 0, "non-target exception entered offline handler");
                checks++;
            }
        }
        for (int caller : new int[]{0, 1001, 10000}) for (boolean candidate : new boolean[]{false, true}) {
            FixtureService service = service(candidate, true);
            service.callingUid = caller;
            service.mNetdService.failure = new UnsupportedOperationException("must not reach netd");
            Throwable actual = invoke(service);
            require(actual instanceof SecurityException && "Only available to AID_SYSTEM".equals(actual.getMessage()),
                    "original caller check changed " + actual);
            order(service, List.of("data:false"));
            noContinuation(service);
            checks++;
        }
    }

    static void beforeTarget() throws Exception {
        reset();
        for (String step : new String[]{"data:true", "quota:lo:17", "alert:lo:7",
                "deny:10021:true", "allow:10022:false", "cleartext:10023:0"}) {
            UnsupportedOperationException error = new UnsupportedOperationException("earlier " + step);
            FixtureService nativeService = service(false, false), candidate = service(true, false);
            full(nativeService); full(candidate);
            nativeService.failures.put(step, error); candidate.failures.put(step, error);
            require(invoke(nativeService) == error && invoke(candidate) == error, "earlier exception hidden " + step);
            order(candidate, nativeService.calls);
            noContinuation(candidate);
            require(!candidate.calls.stream().anyMatch(call -> call.startsWith("firewall:")), "passed earlier failure");
            require(candidate.state().equals(nativeService.state()), "earlier failure state differs");
            checks++;
        }
    }

    static void afterTarget() throws Exception {
        reset();
        List<String> steps = new ArrayList<>();
        for (int chain = 0; chain < 10; chain++) steps.add("sync:" + chain);
        steps.addAll(List.of("battery:get", "battery:note"));
        for (String step : steps) for (Throwable error : new Throwable[]{
                new UnsupportedOperationException("later " + step), new IllegalStateException("later " + step),
                new AssertionError("later " + step)}) {
            FixtureService nativeService = service(false, true), candidate = service(true, true);
            nativeService.failures.put(step, error); candidate.failures.put(step, error);
            UnsupportedOperationException refusal = new UnsupportedOperationException("target only");
            candidate.mNetdService.failure = refusal;
            require(invoke(nativeService) == error && invoke(candidate) == error, "later exception hidden " + step);
            List<String> expected = new ArrayList<>(nativeService.calls);
            expected.add(2, "warning");
            order(candidate, expected);
            require(candidate.calls.get(candidate.calls.size() - 1).equals(step), "continued after later exception");
            require(candidate.warnings.equals(List.of(refusal)), "lost target refusal before later error");
            require(candidate.state().equals(nativeService.state()), "later failure state differs");
            checks++;
        }
        // Retain the existing r2 RemoteException handling at the battery callback.
        FixtureService nativeService = service(false, true), candidate = service(true, true);
        nativeService.batteryFailure = candidate.batteryFailure = new RemoteException("battery Binder died");
        candidate.mNetdService.failure = new UnsupportedOperationException("target");
        require(invoke(nativeService) == null && invoke(candidate) == null, "changed r2 battery RemoteException behavior");
        order(candidate, expected(true, false, true));
        checks++;
        FixtureService warning = service(true, true);
        Throwable warningFailure = new IllegalStateException("warning sink");
        warning.mNetdService.failure = new UnsupportedOperationException("target");
        warning.failures.put("warning", warningFailure);
        require(invoke(warning) == warningFailure, "warning failure hidden");
        order(warning, List.of("data:false", "firewall:1", "warning"));
        checks++;
    }

    static void successTailFailures() throws Exception {
        reset();
        List<String> steps = new ArrayList<>();
        for (int chain = 0; chain < 10; chain++) steps.add("rule:" + chain + ":" + (10100 + chain) + ":1");
        for (int chain = 1; chain <= 6; chain++) steps.add("enable:" + chain + ":true");
        for (String step : steps) {
            Throwable failure = new UnsupportedOperationException("success tail " + step);
            FixtureService nativeService = service(false, true), candidate = service(true, true);
            full(nativeService); full(candidate);
            nativeService.failures.put(step, failure); candidate.failures.put(step, failure);
            require(invoke(nativeService) == failure && invoke(candidate) == failure, "success tail hidden " + step);
            order(candidate, nativeService.calls);
            require(candidate.state().equals(nativeService.state()), "success tail state differs");
            require(candidate.warnings.isEmpty() && candidate.guardReads == 0, "success tail entered offline handler");
            checks++;
        }
    }

    public static void main(String[] args) throws Exception {
        root = Path.of(args[1]).toAbsolutePath();
        require(Files.isDirectory(root), "missing disposable fixture directory");
        switch (args[0]) {
            case "default" -> defaults();
            case "success" -> success();
            case "nonempty" -> nonempty();
            case "drained" -> drained();
            case "snapshot" -> snapshot();
            case "identity" -> identity();
            case "environment" -> environment();
            case "other" -> otherExceptions();
            case "before" -> beforeTarget();
            case "after" -> afterTarget();
            case "success-tail" -> successTailFailures();
            default -> throw new AssertionError(args[0]);
        }
        System.out.println(args[0] + " passed " + checks + " cases");
    }
}
'''


class NasNetworkReadyRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured = os.environ.get("CM17_NETWORK_READY_SOURCE")
        source = Path(configured) if configured else ROOT / "build/service17/NetworkManagementService.java"
        if not configured and not source.exists() and not source.is_symlink():
            raise unittest.SkipTest("Requires private r2 source via CM17_NETWORK_READY_SOURCE")
        if source.is_symlink() or not source.is_file():
            raise AssertionError("The private r2 NMS source must be a regular file")
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != R2_SHA256:
            raise AssertionError("Private NMS source differs from independently pinned android-17.0.0_r2")
        original = raw.decode("utf-8")
        home = os.environ.get("JAVA_HOME")
        compiler = str(Path(home) / "bin/javac") if home else shutil.which("javac")
        cls.java = str(Path(home) / "bin/java") if home else shutil.which("java")
        if not compiler or not cls.java:
            raise AssertionError("Runtime comparisons require a local JDK 17 or newer")
        if not home and sys.platform == "darwin" and compiler == "/usr/bin/javac":
            if subprocess.run(["/usr/libexec/java_home"], capture_output=True).returncode:
                raise AssertionError("Set JAVA_HOME to a local JDK 17 or newer")
        temp = tempfile.TemporaryDirectory(prefix="cm17-nms-jvm-")
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        # Exercise the actual staging entry point, including its independent input check.
        candidate = nas_network_ready.stage(source, cls.work / "candidate").read_text(encoding="utf-8")
        signature = "private void prepareNativeDaemon()"
        methods = {
            "NativeService": extract_method(original, signature),
            "CandidateService": extract_method(candidate, signature),
        }
        # Preserve every guard and its JDK implementation. Redirect only six path literals.
        for path in PATHS:
            literal = f'"{path}"'
            if methods["CandidateService"].count(literal) != 1:
                raise AssertionError(f"Unexpected candidate fixture path {path}")
            methods["CandidateService"] = methods["CandidateService"].replace(
                literal, f"NetworkReadyChecks.fixturePath({literal})")
        helpers = "\n".join(extract_method(original, signature) for signature in (
            "public void setFirewallEnabled(boolean enabled)",
            "private void enforceSystemUid()",
            "private boolean getFirewallChainState(int chain)",
            "private void syncFirewallChainLocked(int chain, String name)",
        ))
        # The extracted private helpers remain private in the common base. The two
        # preparation bodies need the same access as methods in the original class.
        helpers = helpers.replace("private boolean getFirewallChainState",
                                  "final boolean getFirewallChainState")
        helpers = helpers.replace("private void syncFirewallChainLocked",
                                  "final void syncFirewallChainLocked")
        bodies = PRELUDE + helpers + "\n}\n"
        for name, method in methods.items():
            bodies += (f"final class {name} extends FixtureService {{\n"
                       f"    {name}(boolean metered) {{ super(metered); }}\n"
                       "    @Override void run() { prepareNativeDaemon(); }\n"
                       + method + "\n}\n")
        sources = []
        for name, body in STUBS.items():
            package, _, simple = name.rpartition(".")
            path = cls.work / name.replace(".", "/")
            path = path.with_suffix(".java")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"package {package};\n{body}", encoding="utf-8")
            sources.append(path)
        main = cls.work / f"{MAIN}.java"
        main.write_text(bodies + CHECKS, encoding="utf-8")
        sources.append(main)
        result = subprocess.run([compiler, "-J-Xmx128m", "--release", "17", "-encoding", "UTF-8",
                                 "-proc:none", "-classpath", ".", "-d", "classes", *sources],
                                cwd=cls.work, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise AssertionError(f"JVM comparison compilation failed\n{result.stdout}{result.stderr}")

    def run_checks(self, scenario):
        with tempfile.TemporaryDirectory(prefix="fixture-", dir=self.work) as fixture:
            result = subprocess.run([self.java, "-Xmx64m", "-ea", "-cp", "classes", MAIN, scenario, fixture],
                                    cwd=self.work, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, f"{scenario}\n{result.stdout}{result.stderr}")
        self.assertRegex(result.stdout, rf"^{re.escape(scenario)} passed [1-9][0-9]* cases\s*$")
        print(result.stdout.strip(), flush=True)

    def test_default_refusal_preserves_all_sync_and_warning(self):
        self.run_checks("default")

    def test_successful_calls_keep_native_order_and_state_without_offline_guards(self):
        self.run_checks("success")

    def test_enabled_state_and_every_nonempty_rule_table_reject_refusal(self):
        self.run_checks("nonempty")

    def test_initial_nonempty_state_cannot_be_erased_by_replay(self):
        self.run_checks("drained")

    def test_initial_snapshot_holds_both_locks_before_strict_transition(self):
        self.run_checks("snapshot")

    def test_original_system_server_identity_and_live_process_pin(self):
        self.run_checks("identity")

    def test_network_and_filesystem_guards_reject_invalid_or_unreadable_environment(self):
        self.run_checks("environment")

    def test_other_netd_exceptions_and_original_caller_check_are_preserved(self):
        self.run_checks("other")

    def test_earlier_refusal_is_outside_the_adaptation(self):
        self.run_checks("before")

    def test_later_sync_battery_and_warning_failures_remain_visible(self):
        self.run_checks("after")

    def test_success_path_rule_and_chain_failures_match_native(self):
        self.run_checks("success-tail")


if __name__ == "__main__":
    unittest.main(verbosity=2)
