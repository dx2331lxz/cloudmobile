"""Prepare the pinned r2 NetworkManagementService for the isolated offline fixture."""

import argparse
from pathlib import Path
import textwrap

try:
    from .build_offline_maps import offline_guard
    from .nas_alarm import checked_source
except ImportError:
    from build_offline_maps import offline_guard
    from nas_alarm import checked_source


SOURCE = "c31ff2a881dc1d9ee9ff9bb0760d523095e56ad5d13b4ea7b244aa9dba1bac9e"
MARKER = "Offline only: netd refused the default firewall type"
RULES = (
    "mUidFirewallRules", "mUidFirewallStandbyRules", "mUidFirewallDozableRules",
    "mUidFirewallPowerSaveRules", "mUidFirewallRestrictedRules",
    "mUidFirewallLowPowerStandbyRules", "mUidFirewallBackgroundRules",
    "mUidMeteredFirewallAllowRules", "mUidMeteredFirewallDenyUserRules",
    "mUidMeteredFirewallDenyAdminRules",
)


def edit(text):
    start = "            mStrictEnabled = true;\n"
    call = "            setFirewallEnabled(mFirewallEnabled);\n"
    next_call = '\n            syncFirewallChainLocked(FIREWALL_CHAIN_NONE, "");'
    if text.count(start) != 1 or text.count(call + next_call) != 1 or MARKER in text:
        raise ValueError("Unexpected r2 initial firewall call")
    empty_rules = " ||\n                            ".join(f"{name}.size() != 0" for name in RULES)
    guard = offline_guard()
    guard += """        if (!"cloudmobile_x86_64".equals(android.os.SystemProperties.get("ro.product.name"))
                || !"1".equals(android.os.SystemProperties.get("ro.cm17.offline_system_server"))
                || !"1".equals(android.os.SystemProperties.get("ro.cm17.blank_ce"))) {
            throw cmRefusal;
        }
        final String cmPin = android.os.SystemProperties.get("ro.cm17.boot_server");
        final String cmPrefix = android.os.Process.myPid() + ":" + android.system.Os.getppid() + ":";
        if (!cmPin.startsWith(cmPrefix)
                || !cmPin.substring(cmPrefix.length()).matches("[1-9][0-9]*")) {
            throw cmRefusal;
        }
        try {
            final String cmStat = java.nio.file.Files.readString(java.nio.file.Path.of("/proc/self/stat"));
            final String[] cmFields = cmStat.substring(cmStat.lastIndexOf(')') + 2).trim().split(" +");
            if (cmFields.length < 20 || !cmPin.equals(cmPrefix + cmFields[19])) throw cmRefusal;
        } catch (java.io.IOException cmError) {
            throw new IllegalStateException("Cannot confirm original SystemServer", cmError);
        }
"""
    snapshot = """            final boolean cmEmptyStartup;
            synchronized (mRulesLock) {
                cmEmptyStartup = !mFirewallEnabled && !mDataSaverMode && mActiveQuotas.isEmpty()
                        && mActiveAlerts.isEmpty() && mUidCleartextPolicy.size() == 0
                        && mUidRejectOnMetered.size() == 0 && mUidAllowOnMetered.size() == 0;
            }
"""
    new = """            try {
                setFirewallEnabled(mFirewallEnabled);
            } catch (UnsupportedOperationException cmRefusal) {
                // Keep netd's refusal visible. Only the disconnected default state is tolerable.
                if (!cmEmptyStartup || mFirewallEnabled || mDataSaverMode || !mActiveQuotas.isEmpty()
                        || !mActiveAlerts.isEmpty() || mUidCleartextPolicy.size() != 0) {
                    throw cmRefusal;
                }
                synchronized (mRulesLock) {
                    if (mUidRejectOnMetered.size() != 0 || mUidAllowOnMetered.size() != 0 ||
                            """ + empty_rules + """) {
                        throw cmRefusal;
                    }
                    // r2 pre-enables these two empty metered chains in its constructor.
                    for (int cmIndex = 0; cmIndex < mFirewallChainStates.size(); cmIndex++) {
                        final int cmChain = mFirewallChainStates.keyAt(cmIndex);
                        if (!mUseMeteredFirewallChains
                                || (cmChain != FIREWALL_CHAIN_METERED_DENY_USER
                                    && cmChain != FIREWALL_CHAIN_METERED_DENY_ADMIN)
                                || !mFirewallChainStates.valueAt(cmIndex)) throw cmRefusal;
                    }
                }
""" + textwrap.indent(guard, "        ") + f'                Slog.w(TAG, "{MARKER}", cmRefusal);\n' + "            }\n"
    return text.replace(start, snapshot + start).replace(call + next_call, new + next_call)


def stage(source, work):
    text = edit(checked_source(source, SOURCE))
    work.mkdir(mode=0o700)
    output = work / "NetworkManagementService.java"
    with output.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    print(stage(args.source, args.work))
