"""Build the offline diagnostic JAR in a fresh directory from a trusted r2 Ninja graph."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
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
LOCALNET_MARKER = "Offline only: local network event listener unavailable"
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
    new = """        if (android.os.Process.myUid() != 1000 || !"userdebug".equals(android.os.Build.TYPE)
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
        android.util.Log.w("CM17Maps", "Offline only: local network event listener unavailable");
        mLocalNetEventListener = null;"""
    return replace(text, old, new)


def prepare(work, *, nas_offline=False):
    inputs = INPUTS | {CS: CS_DIGEST} if nas_offline else INPUTS
    for path, expected in inputs.items():
        if path.is_symlink() or digest(path) != expected:
            raise ValueError(f"Unexpected r2 input {path}")
    if nas_offline:
        (work / CS.name).write_text(edit_localnet(CS.read_text()))
    for path in SERVER_SOURCES:
        (work / path.name).write_text(edit(path, path.read_text()))
    for name in ("OfflineMaps.java", "OfflineMapRuntime.java"):
        shutil.copyfile(HERE / name, work / name)


def build(parent, *, nas_offline=False):
    if not re.fullmatch(r"/[a-zA-Z0-9._/-]+", str(parent)) or not parent.is_absolute():
        raise ValueError("Expected an absolute build directory")
    work = Path(tempfile.mkdtemp(prefix="maps-", dir=parent))
    print(work, flush=True)
    prepare(work, nas_offline=nas_offline)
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
    args = parser.parse_args()
    build(args.output_parent.resolve(), nas_offline=args.nas_offline)
