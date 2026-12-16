#!/system/bin/sh
# Strict, read-only foreground snapshot. Run as Android system on the blank display.
set -eu
for pair in sys.boot_completed=1 init.svc.bootanim=stopped service.bootanim.exit=1; do
    value=$(getprop "${pair%=*}")
    test "$value" = "${pair#*=}"
done
for name in zygote zygote64 system_server com.android.systemui com.android.launcher3; do
    pid=$(pidof "$name")
    case "$pid" in ''|0*|*[!0-9]*) exit 1 ;; esac
done
users=$(dumpsys user)
printf '%s\n' "$users" | grep -Eq '^[[:space:]]*Started users state: \[0=RUNNING_UNLOCKED\]$'
windows=$(dumpsys window)
focus=$(printf '%s\n' "$windows" | grep -E '^[[:space:]]*mCurrentFocus=')
test "$(printf '%s\n' "$focus" | wc -l)" -eq 1
printf '%s\n' "$focus" | grep -E '^[[:space:]]*mCurrentFocus=Window\{[0-9a-f]+ u0 com\.android\.launcher3/com\.android\.launcher3\.uioverrides\.QuickstepLauncher\}$'
