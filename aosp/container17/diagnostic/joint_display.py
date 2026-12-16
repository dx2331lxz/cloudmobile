"""Accept only r2 main-thread evidence from the original SystemServer child."""

from pathlib import Path
import re
import sys


def no_system_other(data):
    """Make a temporary r2 property overlay for a rootfs with no second slot."""
    keys = (b"ro.build.version.sdk_full=37.2\n", b"ro.postinstall.fstab.prefix=/system\n",
            b"ro.cp_system_other_odex=1\n")
    lines = data.splitlines(keepends=True)
    for expected in keys:
        name = expected.partition(b"=")[0]
        if [line for line in lines if line.partition(b"=")[0].strip() == name] != [expected]:
            raise ValueError("Unexpected or duplicate system property")
    lines[lines.index(keys[-1])] = b"ro.cp_system_other_odex=0\n"
    return b"".join(lines)


def verify_input_status(pid, parent, status):
    """Read the original child in the container's PID namespace after dropping root."""
    fields = {}
    for line in status.splitlines():
        key, _, value = line.partition(":")
        if key in fields:
            raise ValueError("Duplicate process field")
        fields[key] = value.strip()
    if (min(pid, parent) <= 1 or pid == parent or fields.get("Pid") != str(pid)
            or fields.get("PPid") != str(parent) or fields.get("Uid", "").split() != ["1000"] * 4
            or fields.get("NoNewPrivs") != "1"):
        raise ValueError("Unexpected SystemServer identity")
    # The child can drop its bounding set after fork. EventHub uses the effective set.
    for key in ("CapEff", "CapPrm", "CapBnd"):
        value = fields.get(key, "")
        if not re.fullmatch("[0-9a-f]{16}", value) or int(value, 16) & (1 << 35):
            raise ValueError(f"Invalid {key} or unexpected WAKE_ALARM")
        if key != "CapBnd" and not int(value, 16) & (1 << 36):
            raise ValueError(f"Missing BLOCK_SUSPEND in {key}")


def verify_progress(pid, log, health=False, user_zero=False, power_hal=False, supervision=False,
                    input_service=False, protolog=False, platform_flags=False):
    timing = re.compile(rf"^\S+\s+\S+\s+{pid}\s+{pid}\s+[VDI] SystemServerTiming:\s+(.*)$", re.M)
    events = timing.findall(log)
    expected = (r"StartDisplayManager", r"StartDisplayManager took to complete: \d+ms",
                r"WaitForDisplay", r"WaitForDisplay took to complete: \d+ms", r"StartDomainVerificationService")
    protolog = protolog or platform_flags
    input_service = input_service or protolog
    supervision = supervision or input_service
    power_hal = power_hal or supervision
    if health or user_zero or power_hal:
        expected += (r"StartPackageManagerService", r"StartPackageManagerService took to complete: \d+ms",
                     r"StartBatteryService", r"StartBatteryService took to complete: \d+ms", r"StartUsageService")
    if user_zero or power_hal:
        expected += (r"InstallSystemProviders", r"InstallSystemProviders took to complete: \d+ms", r"StartDropBoxManager")
    if power_hal:
        expected += (r"StartHintManager", r"StartHintManager took to complete: \d+ms", r"StartRoleManagerService")
    if supervision:
        expected += (r"StartSupervisionService", r"StartSupervisionService took to complete: \d+ms",
                     r"StartDynamicSystemService")
    if input_service:
        if "Input must be able to block suspend" in log:
            raise ValueError("EventHub rejected the effective capabilities")
        expected += (r"StartInputManagerService", r"StartInputManagerService took to complete: \d+ms",
                     r"DeviceStateManagerService")
    if protolog:
        expected += (r"StartWindowManagerService", r"StartWindowManagerService took to complete: \d+ms",
                     r"SetWindowManagerService", r"SetWindowManagerService took to complete: \d+ms",
                     r"WindowManagerServiceOnInitReady", r"StartInputManager",
                     r"StartInputManager took to complete: \d+ms", r"DisplayManagerWindowManagerAndInputReady")
        registered = re.compile(
            rf"^\S+\s+\S+\s+{pid}\s+{pid}\s+I ProtoLogConfigListener:\s+Connected and registered client "
            r"with \d+ groups to ProtoLogConfigurationService \(viewerConfig=/etc/core\.protolog\.pb\)$", re.M)
        matches = list(registered.finditer(log))
        start = next((m for m in timing.finditer(log) if m[1] == "SetWindowManagerService"), None)
        end = next((m for m in timing.finditer(log) if m[1] == "WindowManagerServiceOnInitReady"), None)
        if (len(matches) != 1 or not start or not end or not start.end() < matches[0].start() < end.start()
                or "Only trusted viewer config files" in log):
            raise ValueError("No verified core ProtoLog registration during window setup")
    if platform_flags:
        if ("Invalid feature flag:" in log or "Failed to load aconfig package android.security" in log
                or "Failed to load aconfig package android.permission.flags" in log):
            raise ValueError("Platform flag lookup failed")
        expected += (r"StartAdvancedProtectionService", r"StartAdvancedProtectionService took to complete: \d+ms",
                     r"StartTradeInModeService")
    if pid <= 1 or "FATAL EXCEPTION IN SYSTEM PROCESS" in log:
        raise ValueError("Invalid or failed SystemServer")
    last = -1
    for pattern in expected:
        matches = [index for index, event in enumerate(events) if re.fullmatch(pattern, event)]
        if len(matches) != 1 or matches[0] <= last:
            raise ValueError(f"Missing, duplicated or out-of-order SystemServer event {pattern}")
        last = matches[0]


if __name__ == "__main__" and sys.argv[1] == "--no-system-other":
    source, dest = map(Path, sys.argv[2:])
    data = no_system_other(source.read_bytes())
    with dest.open("xb") as output:
        output.write(data)
    dest.chmod(0o644)
elif __name__ == "__main__" and sys.argv[1] == "--input-status":
    verify_input_status(int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]).read_text())
elif __name__ == "__main__":
    options = {"--user0": "user_zero", "--health": "health", "--power-hal": "power_hal",
               "--supervision": "supervision", "--input": "input_service", "--protolog": "protolog",
               "--aconfig": "platform_flags"}
    flags = {options[sys.argv[1]]: True} if len(sys.argv) == 4 else {}
    verify_progress(int(sys.argv[-2]), Path(sys.argv[-1]).read_text(errors="replace"), **flags)
