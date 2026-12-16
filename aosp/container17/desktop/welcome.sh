#!/system/bin/sh
# Window and user queries require the system UID. Never inject input from a health check.
set -eu
export PATH=/system/bin
end=$((SECONDS + 60))
launcher() {
    users=$(dumpsys user) || return 1
    windows=$(dumpsys window) || return 1
    echo "$users" | grep -Eq '^[[:space:]]*Started users state: \[0=RUNNING_UNLOCKED\]$' || return 1
    echo "$windows" | grep -Eq 'mFocusedApp=ActivityRecord\{[^}]* u0 com\.android\.launcher3/\.uioverrides\.QuickstepLauncher '
}
shade() {
    power=$(dumpsys power) || return 1
    trust=$(dumpsys trust) || return 1
    echo "$power" | grep -Eq '^[[:space:]]*mWakefulness=Awake$' || return 1
    echo "$trust" | grep -Eq 'id=0, .+\(current\): .+deviceLocked=0,' || return 1
    echo "$windows" | grep -q 'screenState=SCREEN_STATE_ON' || return 1
    echo "$windows" | grep -Eq '^[[:space:]]*mCurrentFocus=Window\{[0-9a-f]+ u0 NotificationShade\}$'
}
until launcher; do
    test "$SECONDS" -lt "$end"
    sleep 1
done
setprop cm17.desktop.focus launcher
until wake=$(getprop cm17.desktop.wake) && [ "$wake" = sent ]; do
    test "$SECONDS" -lt "$end"
    sleep .5
done
sleep 2
swipe=no
while [ "$SECONDS" -lt "$end" ]; do
    if sh /system/etc/cm17/health.sh; then
        setprop cm17.desktop.focus home
        exit 0
    fi
    if [ "$swipe" = no ] && launcher && shade; then
        setprop cm17.desktop.focus shade
        swipe=yes
    fi
    sleep 1
done
exit 1
