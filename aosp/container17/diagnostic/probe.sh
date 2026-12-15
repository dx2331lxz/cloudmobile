#!/system/bin/sh
# Record only boot diagnostics. Never write Android properties.
set -eu
export PATH=/system/bin
case "$1" in
    properties)
        exec >>/dev/cm17-report
        getprop ro.build.fingerprint
        getprop ro.build.version.sdk_full
        readlink /proc/1/exe
        uname -r
        test ! -e /dev/kvm
        echo "No KVM device"
        /apex/com.android.sdkext/bin/derive_classpath /dev/cm17-classpath
        grep -q '^export BOOTCLASSPATH /' /dev/cm17-classpath
        grep -q '^export SYSTEMSERVERCLASSPATH /' /dev/cm17-classpath
        echo "Classpath generated"
        ;;
    unprivileged)
        test "$(id -u)" = 2000
        timeout 4 service check manager > /tmp/cm17-lookup
        ;;
    manager)
        exec >>/dev/cm17-report
        test "$(id -u)" = 0
        timeout 4 service check manager > /dev/cm17-lookup
        grep -Fx 'Service manager: found' /dev/cm17-lookup
        grep -Fx 'Service manager: not found' /tmp/cm17-lookup
        echo "UID 2000 denied and root lookup succeeded"
        ;;
    logd)
        test "$(getprop ro.logd.kernel)" = false
        test "$(getprop ro.logd.auditd)" = false
        test "$(getprop init.svc.logd)" = running
        test "$(getprop logd.ready)" = true
        pid=$(pidof logd)
        test -n "$pid"
        marker="cm17-logd-$pid-$$"
        log -b main -t CM17Probe "$marker"
        # Only emit a result for this process's marker, never the contents of the buffer.
        timeout 3 logcat -b main -d -v raw -s CM17Probe:I | grep -Fxq "$marker"
        test "$(pidof logd)" = "$pid"
        echo "logd pid=$pid ready, main buffer round trip passed"
        ;;
    state)
        for key in init.svc.servicemanager init.svc.logd logd.ready ro.logd.kernel ro.logd.auditd \
                   init.svc.vold init.svc.vendor.keymint-default init.svc.keystore2 apexd.status \
                   keystore.module_hash.sent keystore.boot_level ro.casefolding.adjusted init.svc.odsign \
                   odsign.key.done odsign.verification.done odsign.verification.success \
                   bpf.progs_loaded init.svc.netd init.svc.bpfloader \
                   init.svc.zygote init.svc.zygote_secondary init.svc.surfaceflinger \
                   sys.boot_completed; do
            printf "%s=%s " "$key" "$(getprop "$key")"
        done
        for name in logd vold keystore2 zygote64 zygote system_server surfaceflinger; do
            printf "%s=%s " "$name" "$(pidof "$name")"
        done
        echo
        ;;
    *) exit 2 ;;
esac
