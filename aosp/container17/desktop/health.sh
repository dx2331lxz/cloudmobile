#!/system/bin/sh
# Strict, read-only foreground snapshot. Run as Android system on the blank display.
set -eu
mode=${1:---home}
test "$#" -le 1
case "$mode" in --home|--launcher|--shade|--sleeping-launcher) ;; *) exit 2 ;; esac
for pair in sys.boot_completed=1 init.svc.bootanim=stopped service.bootanim.exit=1; do
    value=$(getprop "${pair%=*}")
    test "$value" = "${pair#*=}"
done
for name in zygote zygote64 system_server com.android.systemui com.android.launcher3; do
    pid=$(pidof "$name")
    case "$pid" in ''|0*|*[!0-9]*) exit 1 ;; esac
done
single() {
    local lines
    lines=$(printf '%s\n' "$1" | grep -E "^[[:space:]]*$2") || return 1
    test "$(printf '%s\n' "$lines" | wc -l)" -eq 1 || return 1
    printf '%s\n' "$lines" | grep -Eq "^[[:space:]]*$2$3$"
}
users=$(dumpsys user)
single "$users" 'Started users state: ' '\[0=RUNNING_UNLOCKED\]'
if [ "$mode" != --launcher ]; then
    power=$(dumpsys power)
    # r2 also prints an unindented numeric value for the display group.
    if [ "$mode" = --sleeping-launcher ]; then
        # The global state and any numeric display-group state must agree.
        if printf '%s\n' "$power" | grep -Eq '^[[:space:]]*mWakefulness=Asleep$'; then
            power=$(printf '%s\n' "$power" | sed '/^mWakefulness=0$/d')
            single "$power" 'mWakefulness=' 'Asleep'
        else
            power=$(printf '%s\n' "$power" | sed '/^mWakefulness=3$/d')
            single "$power" 'mWakefulness=' 'Dozing'
        fi
    else
        power=$(printf '%s\n' "$power" | sed '/^mWakefulness=1$/d')
        single "$power" 'mWakefulness=' 'Awake'
    fi
    trust=$(dumpsys trust)
    single "$trust" 'User "[^"]*" \(id=0, ' '[^)]*\) \(current\): .* deviceLocked=0,.*'
fi
# Sample the application and focused window together as the last Android query.
windows=$(dumpsys window)
single "$windows" 'mFocusedApp=' 'ActivityRecord\{[0-9a-f]+ u0 com\.android\.launcher3/\.uioverrides\.QuickstepLauncher t[0-9]+\}'
if [ "$mode" = --launcher ]; then exit 0; fi
if [ "$mode" = --sleeping-launcher ]; then
    single "$windows" 'screenState=' 'SCREEN_STATE_OFF'
    # The display can have no focused window while asleep. Reject unrelated
    # or conflicting windows even when the focused application is Launcher3.
    single "$windows" 'mCurrentFocus=' '(null|Window\{[0-9a-f]+ u0 (NotificationShade|com\.android\.launcher3/com\.android\.launcher3\.uioverrides\.QuickstepLauncher)\})'
    exit 0
fi
single "$windows" 'screenState=' 'SCREEN_STATE_ON'
if [ "$mode" = --shade ]; then
    single "$windows" 'mCurrentFocus=' 'Window\{[0-9a-f]+ u0 NotificationShade\}'
else
    single "$windows" 'mCurrentFocus=' 'Window\{[0-9a-f]+ u0 com\.android\.launcher3/com\.android\.launcher3\.uioverrides\.QuickstepLauncher\}'
fi
printf '%s\n' "$windows" | grep -E '^[[:space:]]*mCurrentFocus='
