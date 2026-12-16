#!/system/bin/sh
# Run only inside the blank, offline NAS fixture after the private mounts check.
set -eu
export PATH=/system/bin
test "$(id -u)" = 0
test -e /.dockerenv
test "$(getprop ro.product.name)" = cloudmobile_x86_64
test "$(getprop ro.build.type)" = userdebug
test "$(getprop ro.debuggable)" = 1
test "$(getprop ro.cm17.offline_system_server)" = 1
test -z "$(getprop ro.cm17.offline_app_labels)"
test -z "$(getprop init.svc.zygote)$(getprop init.svc.zygote_secondary)"
test -z "$(getprop sys.boot_completed)"
test ! -e /sys/fs/selinux/enforce
test -r /proc/filesystems
if grep -q selinuxfs /proc/filesystems; then exit 1; fi
test "$(readlink /proc/self/ns/mnt)" = "$(readlink /proc/1/ns/mnt)"
test "$(stat -c %d:%i /data/user/0)" = "$(stat -c %d:%i /data/data)"
test -z "$(ls -A /data/app)"
test ! -e /data/system/packages.list
test ! -L /data_mirror
test -d /data_mirror
test -z "$(ls -A /data_mirror)"
grep -E ' /data rw,[^ ]* - tmpfs ' /proc/1/mountinfo | grep nosuid | grep -q nodev
test "$(grep -c : /proc/self/net/dev)" = 1
grep -q 'lo:' /proc/self/net/dev
if grep -Eq ' /data_mirror(/| )| shared:' /proc/1/mountinfo; then exit 1; fi
# r2 Zygote bind-mounts this source for MOUNT_EXTERNAL_INSTALLER. The
# blank fixture has no FUSE/OBB storage. Give it an empty, private view.
awk '
    $5 == "/mnt" {
        count++
        if ($4 != "/" || $6 !~ /^rw,/ || $6 !~ /,nosuid(,|$)/ ||
                $6 !~ /,nodev(,|$)/ || !/ - tmpfs /) bad = 1
    }
    $5 ~ /^\/mnt\/installer(\/|$)/ { bad = 1 }
    END { exit !(count == 1 && !bad) }
' /proc/1/mountinfo
test ! -L /mnt/installer
test ! -e /mnt/installer
umask 077
mkdir /mnt/installer
mkdir /mnt/installer/0
chown 2000:9997 /mnt/installer/0
chmod 0710 /mnt/installer/0
test "$(stat -c %u:%g:%a /mnt/installer)" = 0:0:700
test "$(stat -c %u:%g:%a /mnt/installer/0)" = 2000:9997:710
test "$(stat -c %d /mnt/installer/0)" = "$(stat -c %d /mnt)"
test -z "$(ls -A /mnt/installer/0)"
mount -t tmpfs -o nodev,noexec,nosuid,mode=0700,uid=0,gid=1000,size=1m tmpfs /data_mirror
test "$(stat -c %u:%g:%a /data_mirror)" = 0:1000:700
mkdir -p /data_mirror/data_ce/null /data_mirror/data_de/null
mirror() {
    test -d "$1"
    test ! -L "$1"
    test "$(stat -c %d "$1")" = "$(stat -c %d /data)"
    mkdir "$2"
    mount -o bind "$1" "$2"
    test "$(stat -c %d:%i "$1")" = "$(stat -c %d:%i "$2")"
    echo "Verified private mirror $2"
}
mirror /data/data /data_mirror/data_ce/null/0
mirror /data/user_de/0 /data_mirror/data_de/null/0
mirror /data/misc/profiles/cur /data_mirror/cur_profiles
mirror /data/misc/profiles/ref /data_mirror/ref_profiles
setprop ro.cm17.offline_app_labels 1
test "$(getprop ro.cm17.offline_app_labels)" = 1
