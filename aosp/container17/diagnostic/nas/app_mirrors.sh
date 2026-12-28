#!/system/bin/sh
# Run only inside the blank, offline NAS fixture after the private mounts check.
set -eu
export PATH=/system/bin
expect() {
    local wanted=$1 actual
    shift
    actual=$("$@") || return 1
    test "$actual" = "$wanted"
}
expect 0 id -u
test -e /.dockerenv
expect cloudmobile_x86_64 getprop ro.product.name
expect userdebug getprop ro.build.type
expect 1 getprop ro.debuggable
expect 1 getprop ro.cm17.offline_system_server
expect '' getprop ro.cm17.offline_app_labels
expect '' getprop init.svc.zygote
expect '' getprop init.svc.zygote_secondary
expect '' getprop sys.boot_completed
test ! -e /sys/fs/selinux/enforce
test -r /proc/filesystems
if grep -q selinuxfs /proc/filesystems; then exit 1; else test "$?" -eq 1; fi
reference=$(readlink /proc/1/ns/mnt)
test -n "$reference"
expect "$reference" readlink /proc/self/ns/mnt
reference=$(stat -c %d:%i /data/data)
test -n "$reference"
expect "$reference" stat -c %d:%i /data/user/0
expect '' ls -A /data/app
test ! -e /data/system/packages.list
test ! -L /data_mirror
test -d /data_mirror
expect '' ls -A /data_mirror
awk '$5=="/data" && $6~/^rw,/ && $6~/,nosuid(,|$)/ && $6~/,nodev(,|$)/ && / - tmpfs / {n++}
     END {exit n!=1}' /proc/1/mountinfo
expect 1 grep -c : /proc/self/net/dev
grep -q 'lo:' /proc/self/net/dev
if grep -Eq ' /data_mirror(/| )| shared:' /proc/1/mountinfo; then exit 1; else test "$?" -eq 1; fi
# r2 Zygote uses these installer and pass-through views. The /mnt tmpfs
# hides init.rc's directories, so recreate only the empty, private layout.
awk '
    $5 == "/mnt" {
        count++
        if ($4 != "/" || $6 !~ /^rw,/ || $6 !~ /,nosuid(,|$)/ ||
                $6 !~ /,nodev(,|$)/ || !/ - tmpfs /) bad = 1
        for (i = 7; i <= NF && $i != "-"; i++)
            if ($i ~ /^(shared|master|propagate_from):/ || $i == "unbindable") bad = 1
    }
    $5 ~ /^\/mnt\/(installer|pass_through)(\/|$)/ { bad = 1 }
    END { exit !(count == 1 && !bad) }
' /proc/1/mountinfo
test ! -L /mnt
test -d /mnt
test ! -L /mnt/installer
test ! -e /mnt/installer
test ! -L /mnt/pass_through
test ! -e /mnt/pass_through
reference=$(stat -c %d /mnt)
test -n "$reference"
umask 077
mkdir /mnt/installer
mkdir /mnt/installer/0
chown 2000:9997 /mnt/installer/0
chmod 0710 /mnt/installer/0
expect 0:0:700 stat -c %u:%g:%a /mnt/installer
expect 2000:9997:710 stat -c %u:%g:%a /mnt/installer/0
expect "$reference" stat -c %d /mnt/installer/0
expect '' ls -A /mnt/installer/0
# android-17.0.0_r2 system/core/rootdir/init.rc creates root:root 0700
# and the four user-0 descendants as root:media_rw (1023) 0710. No FUSE,
# OBB, host storage, symlinks or bind mounts are supplied by this fixture.
mkdir /mnt/pass_through
chown 0:0 /mnt/pass_through
chmod 0700 /mnt/pass_through
expect 0:0:700 stat -c %u:%g:%a /mnt/pass_through
expect "$reference" stat -c %d /mnt/pass_through
expect '' ls -A /mnt/pass_through
for path in /mnt/pass_through/0 /mnt/pass_through/0/self \
        /mnt/pass_through/0/emulated /mnt/pass_through/0/emulated/0; do
    test ! -L "$path"
    mkdir "$path"
    chown 0:1023 "$path"
    chmod 0710 "$path"
    expect 0:1023:710 stat -c %u:%g:%a "$path"
    expect "$reference" stat -c %d "$path"
    expect '' ls -A "$path"
done
mount -t tmpfs -o nodev,noexec,nosuid,mode=0700,uid=0,gid=1000,size=1m tmpfs /data_mirror
expect 0:1000:700 stat -c %u:%g:%a /data_mirror
mkdir -p /data_mirror/data_ce/null /data_mirror/data_de/null
mirror() {
    test -d "$1"
    test ! -L "$1"
    reference=$(stat -c %d /data)
    test -n "$reference"
    expect "$reference" stat -c %d "$1"
    mkdir "$2"
    mount -o bind "$1" "$2"
    reference=$(stat -c %d:%i "$2")
    test -n "$reference"
    expect "$reference" stat -c %d:%i "$1"
    echo "Verified private mirror $2"
}
mirror /data/data /data_mirror/data_ce/null/0
mirror /data/user_de/0 /data_mirror/data_de/null/0
mirror /data/misc/profiles/cur /data_mirror/cur_profiles
mirror /data/misc/profiles/ref /data_mirror/ref_profiles
setprop ro.cm17.offline_app_labels 1
expect 1 getprop ro.cm17.offline_app_labels
