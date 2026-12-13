#!/usr/bin/env bash
set -euo pipefail
umask 077
export PATH="/sdk/platform-tools:/sdk/emulator:$PATH"
export ANDROID_EMULATOR_HOME=/state/.android
name=cloudmobile17
dir="$ANDROID_AVD_HOME/$name.avd"
images=system-images/android-37.2/google_apis_ps16k/x86_64
sys=/sdk/$images
test -s "$sys/system.img" && test -s "$sys/vendor.img" && test -s "$sys/ramdisk.img"
mkdir -p "$dir" "$XDG_RUNTIME_DIR" "$TMPDIR"
chmod 700 "$XDG_RUNTIME_DIR" "$TMPDIR"
cat > "$ANDROID_AVD_HOME/$name.ini" <<EOF
avd.ini.encoding=UTF-8
path=$dir
path.rel=avd/$name.avd
target=android-37.2
EOF
cat > "$dir/config.ini" <<EOF
AvdId=$name
avd.ini.displayname=CloudMobile Android 17
abi.type=x86_64
hw.cpu.arch=x86_64
hw.cpu.ncore=4
hw.ramSize=4096
hw.lcd.width=720
hw.lcd.height=1280
hw.lcd.density=320
hw.keyboard=yes
hw.gpu.enabled=yes
hw.gpu.mode=swiftshader
hw.audioInput=no
hw.camera.back=none
hw.camera.front=none
hw.mainKeys=no
hw.device.name=cloudmobile17
disk.dataPartition.size=8G
image.sysdir.1=$images/
tag.id=google_apis,page_size_16kb
tag.display=Google APIs,16 KB Page Size
PlayStore.enabled=false
showDeviceFrame=no
skin.name=720x1280
skin.path=720x1280
EOF
emulator -accel-check
exec emulator -avd "$name" -port 5554 -accel on -cores 4 -memory 4096 \
    -gpu swiftshader -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics
