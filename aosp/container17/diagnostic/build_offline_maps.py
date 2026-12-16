"""Build the offline diagnostic JAR in a fresh directory from a trusted r2 Ninja graph."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
import zipfile


HERE = Path(__file__).resolve().parent
MOD = Path("packages/modules/Connectivity")
TEST = MOD / "staticlibs/testutils/devicetests/com/android/testutils/TestBpfMap.java"
JAVA = MOD / "service/src/com/android/server"
STATS = MOD / "service-t/src/com/android/server/net"
BPF = JAVA / "BpfNetMaps.java"
CLAT = JAVA / "connectivity/ClatCoordinator.java"
NET = STATS / "NetworkStatsService.java"
IFACE = STATS / "BpfInterfaceMapHelper.java"
CS = JAVA / "ConnectivityService.java"
CS_DIGEST = "b6812bf4b2f223328ba2d083cf35b64ac8cb55ff86aae6d38e40821599cd7db9"
PERMISSIONS = JAVA / "connectivity/PermissionMonitor.java"
PERMISSIONS_DIGEST = "eb5fd25686c1c067cbf69a0ef2c449dfd0de72a47abda09ec8aaea3d851e3cca"
LOCALNET_MARKER = "Offline only: local network event listener unavailable"
ALERT_MARKER = "Offline only: netd rejected the global bandwidth alert"
PROFILE_MARKER = "Offline only: netd rejected an empty network allowlist"
NOTICE_MARKER = "Offline only: netd rejected the UID permission notification"
LOOPBACK_MARKER = "Offline only: loopback event ring buffer unavailable"
TRANSPORT_MARKER = "Offline only: no interfaces for transport"
UID_STATS_MARKER = "Offline only: UID traffic statistics unavailable"
SERVER_SOURCES = (BPF, CLAT, NET, IFACE)
INPUTS = {
    TEST: "6e7bd79e3f115965f0636cd6890b8c3f60321e438d820798e1f5f8a9be946f2d",
    BPF: "d7acadfbdd890e2c3853a71872e281078cd20d183662cf8150489c40b672078b",
    CLAT: "362abf236244e378221555afb2df2b266b0928ea42decec14a185dc9aa0e0a38",
    NET: "77e79fe4f68c55527a3aacbd16f0b70a1fb95eb1e7daa53a74f8517f5eaa3dd6",
    IFACE: "22eb44eaeadeb7b5000e68f14187883c05d252ea847c21a1e32d74804ba175fd",
    MOD / "framework/src/android/net/BpfNetMapsConstants.java":
        "71b98ee3bb0371407cac351b6e22ab150af004d26b56a27250abfc9e7978a7c8",
    MOD / "staticlibs/device/com/android/net/module/util/IBpfMap.java":
        "015730264b77af0760751aec58f307163da62acf934264353f4194d5200f5257",
    MOD / "staticlibs/device/com/android/net/module/util/BpfBoolean.java":
        "81de844e62776256ea248465161b268c5544a34b771ee28c12ae372aab653a0d",
}
SOONG = Path("out/container17/soong/.intermediates") / MOD
MERGED = SOONG / "service/service-connectivity/android_common_apex31"
JAR = "service-connectivity.jar"
STOCK = "50603c8931eb1cc4e41bc972cf01498daae49ad2525b57052f20e7ef3a0384ce"
OUTPUT = MERGED / "dex-withres-aligned" / JAR
PRE = [SOONG / f"{folder}/{name}/android_common_apex31/javac/{name}.jar" for folder, name in (
    ("service", "service-connectivity-pre-jarjar"),
    ("service-t", "service-connectivity-tiramisu-pre-jarjar"),
)]
TARGETS = PRE + [MERGED / folder / JAR for folder in (
    "combined", "jarjar", "withres", "dex", "aligned", "dex-withres", "dex-withres-aligned")]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Unexpected number of occurrences of {old}")
    return text.replace(old, new)


def edit(path, text):
    if path not in SERVER_SOURCES:
        raise ValueError(f"Unexpected Connectivity server source {path}")
    factory = "com.android.server.OfflineMaps.open("
    if path == BPF:
        text = replace(text, "SingleWriterBpfMap.getSingleton(", factory, 9)
        text = replace(text, "new BpfBoolean(LOOPBACK_PERMISSION_ENABLED_MAP_PATH, true)",
                       "new BpfBoolean(" + factory + "LOOPBACK_PERMISSION_ENABLED_MAP_PATH, S32.class, Bool.class))")
    if path == CLAT:
        # Neither CLAT data plane map is a substitute for a shared cookie table.
        return replace(text, "new BpfMap<>(COOKIE_TAG_MAP_PATH,", factory + "COOKIE_TAG_MAP_PATH,")
    if path == IFACE:
        text = replace(text, "BpfMap.BPF_F_RDONLY, S32.class, InterfaceMapValue.class",
                       "S32.class, InterfaceMapValue.class")
    return replace(text, "new BpfMap<>(", factory, 6 if path == NET else 1)


def edit_localnet(text):
    """Only for the NAS offline copy. Fail closed on a different listener or environment."""
    old = """        if (mDeps.isAtLeast26Q2()) {
            mLocalNetEventListener = mDeps.getLocalNetEventListener(
                    mContext.getPackageManager(),
                    mContext.getSystemService(AppOpsManager.class),
                    mHandler.getLooper());
        } else {
            mLocalNetEventListener = null;
        }"""
    new = offline_guard() + """        android.util.Log.w("CM17Maps", "Offline only: local network event listener unavailable");
        mLocalNetEventListener = null;"""
    return replace(text, old, new)


def offline_guard():
    return """        if (android.os.Process.myUid() != 1000 || !"userdebug".equals(android.os.Build.TYPE)
                || !new java.io.File("/.dockerenv").exists()
                || new java.io.File("/sys/fs/bpf/netd_shared").exists()) {
            throw new IllegalStateException("Expected isolated userdebug SystemServer");
        }
        if (!new java.io.File("/system/etc/init/cm17-offline-dns.rc").isFile()
                || !new java.io.File("/dev/socket/dnsproxyd").exists()) {
            throw new IllegalStateException("Missing offline test resolver");
        }
        try (java.io.BufferedReader cmReader = new java.io.BufferedReader(
                new java.io.InputStreamReader(new java.io.FileInputStream("/proc/self/net/dev"),
                        java.nio.charset.StandardCharsets.US_ASCII))) {
            String cmHeader = cmReader.readLine();
            String cmCols = cmReader.readLine();
            String cmDevice = cmReader.readLine();
            if (cmHeader == null || !cmHeader.startsWith("Inter-|")
                    || cmCols == null || !cmCols.startsWith(" face |")
                    || cmDevice == null || !cmDevice.trim().startsWith("lo:")
                    || cmReader.readLine() != null) {
                throw new IllegalStateException("Expected only loopback in private test");
            }
        } catch (java.io.IOException cmException) {
            throw new IllegalStateException("Cannot confirm isolated network", cmException);
        }
"""


def edit_global_alert(text):
    """Keep the real netd call and provider callbacks. Only accept an explicit offline refusal."""
    call = "            mNetd.bandwidthSetGlobalAlert(mGlobalAlertBytes);\n"
    handler = "        } catch (IllegalStateException e) {"
    old = call + handler
    new = (call + "        } catch (UnsupportedOperationException cmRefusal) {\n"
           + textwrap.indent(offline_guard(), "    ")
           + f'            android.util.Log.w("CM17Maps", "{ALERT_MARKER}", cmRefusal);\n' + handler)
    return replace(text, old, new)


def edit_empty_profiles(text):
    """No network agents in this fixture. Never suppress a refused nonempty update."""
    call = "            mNetd.setNetworkAllowlist(configs.toArray(new NativeUidRangeConfig[0]));\n"
    handler = "        } catch (ServiceSpecificException e) {"
    new = (call + "        } catch (UnsupportedOperationException cmRefusal) {\n"
           + "            if (!configs.isEmpty()) throw cmRefusal;\n"
           + textwrap.indent(offline_guard(), "    ")
           + f'            android.util.Log.w("CM17Maps", "{PROFILE_MARKER}", cmRefusal);\n' + handler)
    return replace(text, call + handler, new)


def edit_permission_notices(text):
    """Report both rejected add notifications. Leave revocations and permission decisions intact."""
    start = "            if (add) {\n"
    end = "            } else {\n                mNetd.networkClearPermissionForUser(toIntArray(network));"
    old = new = start
    for name in ("network", "system"):
        call = f"mNetd.networkSetPermissionForUser(PERMISSION_{name.upper()}, toIntArray({name}));"
        old += f"                {call}\n"
        new += ("                try {\n"
                f"                    {call}\n"
                "                } catch (UnsupportedOperationException cmRefusal) {\n"
                + textwrap.indent(offline_guard(), " " * 12)
                + f'                    android.util.Log.w("CM17Maps", "{NOTICE_MARKER} ({name})", cmRefusal);\n'
                "                }\n")
    return replace(text, old + end, new + end)


def edit_loopback(text):
    """The r2 native poller aborts if the kernel map is absent. Check isolation before omitting it."""
    start = "        if (SdkLevel.isAtLeastC()) {\n"
    old = start + "            mDeps.initLoopbackEventConsumer();\n        }"
    new = (start + textwrap.indent(offline_guard(), "    ")
           + f'            android.util.Log.w("CM17Maps", "{LOOPBACK_MARKER}");\n        }}')
    return replace(text, old, new)


def edit_empty_transport(text):
    """An empty transport filter cannot match any rows, even before the BPF map swap."""
    start = ("        PermissionUtils.enforceNetworkStackPermission(mContext);\n        try {\n"
             "            final String[] ifaceArray = getAllIfacesSinceBoot(transport);\n")
    read = "            final NetworkStats stats = getNetworkStatsUidDetail(ifaceArray);"
    new = (start + "            if (ifaceArray.length == 0) {\n"
           + textwrap.indent(offline_guard(), "        ")
           + f'                android.util.Log.w("CM17Maps", "{TRANSPORT_MARKER} " + transport);\n'
           "                return new NetworkStats(SystemClock.elapsedRealtime(), 0);\n"
           "            }\n" + read)
    return replace(text, start + read, new)


def edit_uid_stats(text):
    """Preserve r2 access checks. A missing map is a read error, not a zero-valued UID."""
    access = """    public StatsResult getUidStats(int uid) {
        final int callingUid = Binder.getCallingUid();
        if (callingUid != android.os.Process.SYSTEM_UID && callingUid != uid) {
            return null;
        }
"""
    read = "        return getStatsResultFromEntryOrNull(mDeps.nativeGetUidStat(uid));\n    }"
    unavailable = ('        if (!new java.io.File("/sys/fs/bpf/netd_shared").exists()) {\n'
                   + textwrap.indent(offline_guard(), "    ")
                   + f'            android.util.Log.w("CM17Maps", "{UID_STATS_MARKER}");\n'
                   "            return null;\n        }\n")
    return replace(text, access + read, access + unavailable + read)


def prepare(work, *, nas_offline=False, offline_alert=False, empty_profiles=False,
            permission_notices=False, offline_loopback=False, empty_transport=False, offline_uid_stats=False):
    if not nas_offline and (offline_alert or empty_profiles or permission_notices
                            or offline_loopback or empty_transport or offline_uid_stats):
        raise ValueError("These diagnostics require the offline NAS fixture")
    inputs = INPUTS | {CS: CS_DIGEST} if nas_offline else INPUTS
    if permission_notices:
        inputs = inputs | {PERMISSIONS: PERMISSIONS_DIGEST}
    for path, expected in inputs.items():
        if path.is_symlink() or digest(path) != expected:
            raise ValueError(f"Unexpected r2 input {path}")
    if nas_offline:
        text = edit_localnet(CS.read_text())
        if offline_loopback:
            text = edit_loopback(text)
        (work / CS.name).write_text(edit_empty_profiles(text) if empty_profiles else text)
    if permission_notices:
        (work / PERMISSIONS.name).write_text(edit_permission_notices(PERMISSIONS.read_text()))
    for path in SERVER_SOURCES:
        text = edit(path, path.read_text())
        if offline_alert and path == NET:
            text = edit_global_alert(text)
        if empty_transport and path == NET:
            text = edit_empty_transport(text)
        if offline_uid_stats and path == NET:
            text = edit_uid_stats(text)
        (work / path.name).write_text(text)
    for name in ("OfflineMaps.java", "OfflineMapRuntime.java"):
        shutil.copyfile(HERE / name, work / name)


def build(parent, *, nas_offline=False, offline_alert=False, empty_profiles=False,
          permission_notices=False, offline_loopback=False, empty_transport=False, offline_uid_stats=False):
    if not re.fullmatch(r"/[a-zA-Z0-9._/-]+", str(parent)) or not parent.is_absolute():
        raise ValueError("Expected an absolute build directory")
    work = Path(tempfile.mkdtemp(prefix="maps-", dir=parent))
    print(work, flush=True)
    prepare(work, nas_offline=nas_offline, offline_alert=offline_alert, empty_profiles=empty_profiles,
            permission_notices=permission_notices, offline_loopback=offline_loopback,
            empty_transport=empty_transport, offline_uid_stats=offline_uid_stats)
    if digest(OUTPUT) != STOCK:
        raise ValueError("Stock service JAR mismatch")
    # Only query the local graph. Never run the unmodified actions against the product output.
    actions = subprocess.check_output([
        "prebuilts/build-tools/linux-x86/bin/ninja", "-f", "out/container17/combined-cloudmobile_x86_64.ninja",
        "-t", "commands", "-s", *TARGETS], text=True)
    (work / "original").write_text(actions)
    if hashlib.sha256(actions.encode()).hexdigest() != "64aa6bb8fc397519d0518fe7a8ac631db05701ee7c95ec79874766816603a49d":
        raise ValueError("Inspect changed r2 actions before replay")
    lines = actions.splitlines()
    server = (BPF, CLAT, CS) if nas_offline else (BPF, CLAT)
    if permission_notices:
        server += (PERMISSIONS,)
    for i, sources in enumerate((server, (NET, IFACE))):
        rsp = Path(str(PRE[i]) + ".rsp").read_text().split()
        for path in sources:
            if rsp.count(str(path)) != 1:
                raise ValueError(f"Missing or repeated source {path}")
            rsp[rsp.index(str(path))] = str(work / path.name)
        if i == 0:
            rsp.extend(map(str, [TEST, work / "OfflineMaps.java", work / "OfflineMapRuntime.java"]))
        else:
            lines[i] = replace(lines[i], " -classpath ", f" -classpath {work}/java0/{PRE[0].name}:")
        dest = work / f"java{i}"
        dest.mkdir()
        (dest / (PRE[i].name + ".rsp")).write_text(" ".join(rsp) + "\n")
        lines = [s.replace(str(PRE[i].parent) + "/", str(dest) + "/") for s in lines]
    # Resources and turbine outputs are original inputs. All javac, R8 and zip outputs are private.
    for target in TARGETS[2:]:
        (work / target.parent.name).mkdir()
    (work / "dex_depfile_verifier").mkdir()
    for number, action in enumerate(lines):
        action = action.replace(str(MERGED) + "/", str(work) + "/")
        action = action.replace(str(work / "jarjar/resource"), str(MERGED / "jarjar/resource"))
        (work / f"step-{number}").write_text(action + "\n")
        print("Running", number, TARGETS[number].parent.name, flush=True)
        subprocess.run(["/bin/bash", "-e", "-o", "pipefail", work / f"step-{number}"], check=True)
    jar = work / "dex-withres-aligned" / JAR
    with zipfile.ZipFile(jar) as candidate, zipfile.ZipFile(OUTPUT) as original:
        if candidate.testzip() or candidate.namelist() != original.namelist():
            raise ValueError("Unexpected JAR entries")
        for name in candidate.namelist():
            if name != "classes.dex" and candidate.read(name) != original.read(name):
                raise ValueError(f"Changed resource {name}")
        markers = [b"TestBpfMap", b"OfflineMaps;", b"CM17Maps"]
        if nas_offline:
            markers.append(LOCALNET_MARKER.encode())
        if offline_alert:
            markers.append(ALERT_MARKER.encode())
        if empty_profiles:
            markers.append(PROFILE_MARKER.encode())
        if permission_notices:
            markers.append(NOTICE_MARKER.encode())
        if offline_loopback:
            markers.append(LOOPBACK_MARKER.encode())
        if empty_transport:
            markers.append(TRANSPORT_MARKER.encode())
        if offline_uid_stats:
            markers.append(UID_STATS_MARKER.encode())
        for marker in markers:
            if marker not in candidate.read("classes.dex") or marker in original.read("classes.dex"):
                raise ValueError(f"Unexpected DEX contents for {marker!r}")
    if digest(OUTPUT) != STOCK:
        raise ValueError("Original JAR changed")
    print(digest(jar), jar)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_parent", type=Path)
    parser.add_argument("--nas-offline", action="store_true",
                        help="Use the guarded null local-network listener in the isolated NAS copy")
    parser.add_argument("--offline-alert", action="store_true",
                        help="Handle a refused global alert only in the verified offline NAS environment")
    parser.add_argument("--empty-profiles", action="store_true",
                        help="Report an offline refusal only when the network allowlist is empty")
    parser.add_argument("--permission-notices", action="store_true",
                        help="Record refused network and system UID notifications in the offline NAS fixture")
    parser.add_argument("--offline-loopback", action="store_true",
                        help="Omit the unavailable loopback event consumer in the isolated NAS copy")
    parser.add_argument("--empty-transport", action="store_true",
                        help="Avoid a kernel stats swap when no transport interfaces exist in the NAS fixture")
    parser.add_argument("--offline-uid-stats", action="store_true",
                        help="Return unavailable for UID stats when the offline NAS fixture has no BPF maps")
    args = parser.parse_args()
    build(args.output_parent.resolve(), nas_offline=args.nas_offline, offline_alert=args.offline_alert,
          empty_profiles=args.empty_profiles, permission_notices=args.permission_notices,
          offline_loopback=args.offline_loopback, empty_transport=args.empty_transport,
          offline_uid_stats=args.offline_uid_stats)
