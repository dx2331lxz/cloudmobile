#!/system/bin/sh
# Window and user queries require the system UID. Never inject input from a health check.
set -eu
export PATH=/system/bin
read_clock() {
    local time idle
    read -r time idle </proc/uptime || exit 1
    case "$time" in *.[0-9][0-9]) ;; *) exit 1 ;; esac
    now=${time%.*}${time#*.}
    case "$now" in ''|*[!0-9]*) exit 1 ;; esac
}
check_deadline() {
    read_clock
    test "$now" -lt "$welcome_end" || exit 1
}
# Both services use the same uptime, independent of their shell start times.
read_clock
welcome_end=$((now + 6000))
setprop cm17.desktop.deadline "$welcome_end"
health=/system/etc/cm17/health.sh
probe_window() {
    local status=0
    check_deadline
    sh "$health" "$@" || status=$?
    check_deadline
    return "$status"
}
until probe_window --launcher; do sleep 1; done
setprop cm17.desktop.focus launcher
until wake=$(getprop cm17.desktop.wake) && [ "$wake" = sent ]; do
    check_deadline
    sleep .5
done
check_deadline
sleep 2
next=1
retry=yes
while :; do
    if probe_window; then
        setprop cm17.desktop.focus home
        exit 0
    fi
    # Keyguard can put the display to sleep just after the first wake key.
    # A retry cannot authorize a swipe or mark the desktop ready.
    if [ "$next" -le 3 ] && probe_window --shade; then
        turn=$next
        probe=--shade
        focus=shade$next
        next=$((next + 1))
    elif [ "$retry" = yes ] && [ "$next" -eq 1 ] && probe_window --sleeping-launcher; then
        retry=no
        turn=wake
        probe=--sleeping-launcher
        focus=asleep
    else
        sleep 1
        continue
    fi
    sent=$now
    setprop cm17.desktop.focus "$focus"
    until ack=$(getprop cm17.desktop.wake) && [ "$ack" = "check$turn" ]; do
        check_deadline
        sleep .03
    done
    decision="no$turn"
    if probe_window "$probe"; then
        issued=$now
        if [ "$issued" -ge "$sent" ] && [ "$((issued - sent))" -le 200 ]; then
            decision="yes$turn:$issued"
        fi
    fi
    setprop cm17.desktop.confirm "$decision"
    until ack=$(getprop cm17.desktop.wake) && { [ "$ack" = "done$turn" ] || [ "$ack" = "skip$turn" ]; }; do
        check_deadline
        sleep .3
    done
    check_deadline
    sleep 2
done
