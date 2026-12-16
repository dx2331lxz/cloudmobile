#!/system/bin/sh
# Window and user queries require the system UID. Never inject input from a health check.
set -eu
export PATH=/system/bin
end=$((SECONDS + 60))
health=/system/etc/cm17/health.sh
until sh "$health" --launcher; do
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
    if sh "$health"; then
        setprop cm17.desktop.focus home
        exit 0
    fi
    if [ "$swipe" = no ] && sh "$health" --shade; then
        setprop cm17.desktop.focus shade
        swipe=yes
    fi
    sleep 1
done
exit 1
