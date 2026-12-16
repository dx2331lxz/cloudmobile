#!/system/bin/sh
# Window and user queries require the system UID. Never inject input from a health check.
set -eu
export PATH=/system/bin
end=$((SECONDS + 60))
now_cs() {
    local time idle
    read -r time idle </proc/uptime || return 1
    case "$time" in *.[0-9][0-9]) ;; *) return 1 ;; esac
    echo "${time%.*}${time#*.}"
}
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
next=1
while [ "$SECONDS" -lt "$end" ]; do
    if sh "$health"; then
        setprop cm17.desktop.focus home
        exit 0
    fi
    # A gesture during the first SystemUI transition can leave the shade up.
    # Never authorize the next gesture from a stale snapshot or an old reply.
    if [ "$next" -le 3 ] && sh "$health" --shade; then
        sent=$(now_cs)
        setprop cm17.desktop.focus "shade$next"
        until ack=$(getprop cm17.desktop.wake) && [ "$ack" = "check$next" ]; do
            test "$SECONDS" -lt "$end"
            sleep .03
        done
        decision="no$next"
        if sh "$health" --shade; then
            issued=$(now_cs)
            if [ "$issued" -ge "$sent" ] && [ "$((issued - sent))" -le 200 ]; then
                decision="yes$next:$issued"
            fi
        fi
        setprop cm17.desktop.confirm "$decision"
        until ack=$(getprop cm17.desktop.wake) && { [ "$ack" = "done$next" ] || [ "$ack" = "skip$next" ]; }; do
            test "$SECONDS" -lt "$end"
            sleep .3
        done
        next=$((next + 1))
        sleep 2
    else
        sleep 1
    fi
done
exit 1
