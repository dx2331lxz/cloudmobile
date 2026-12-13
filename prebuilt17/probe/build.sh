#!/usr/bin/env bash
# Build the test APK on Linux using the pinned tools from a synced AOSP tree.
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd -P)
out=${1:?usage: AOSP_ROOT=/path/to/aosp ./build.sh /path/to/output}
aosp=$(cd "${AOSP_ROOT:?set AOSP_ROOT to the synced Android 17 source tree}" && pwd -P)
export JAVA_HOME="$aosp/prebuilts/jdk/jdk21/linux-x86"
tools="$aosp/prebuilts/sdk/tools/linux"
clang="$aosp/prebuilts/clang/host/linux-x86/clang-r596125/bin"
jar="$aosp/prebuilts/sdk/37.2/public/android.jar"
for tool in "$JAVA_HOME/bin/java" "$JAVA_HOME/bin/javac" "$clang/clang" "$clang/llvm-readelf" "$tools/bin/aapt2" "$tools/bin/zipalign" "$tools/lib/d8.jar" "$tools/lib/apksigner.jar" "$jar"; do
    [[ -x $tool || -f $tool ]] || { echo "Missing build tool: $tool" >&2; exit 1; }
done
export PATH="$JAVA_HOME/bin:$tools/bin:$PATH"
mkdir -p "$out"
cd "$out"
build=$(mktemp -d "$PWD/build.XXXXXXXX")
cd "$build"
mkdir -p classes lib/arm64-v8a
"$clang/clang" --target=aarch64-linux-android26 -fuse-ld=lld -nostdlib -fPIC \
    -shared -O2 -Wl,-z,max-page-size=16384,-soname,libarmprobe.so \
    "$src/probe.c" -o lib/arm64-v8a/libarmprobe.so
"$clang/llvm-readelf" -h lib/arm64-v8a/libarmprobe.so | grep 'Machine:.*AArch64'
javac --release 11 -encoding UTF-8 -classpath "$jar" -d classes "$src/ProbeActivity.java"
java -cp "$tools/lib/d8.jar" com.android.tools.r8.D8 --min-api 26 --lib "$jar" \
    --output . classes/dev/cloudmobile/probe/ProbeActivity.class
aapt2 link -I "$jar" --manifest "$src/AndroidManifest.xml" -o raw.apk
zip -q raw.apk classes.dex lib/arm64-v8a/libarmprobe.so
zipalign -f 4 raw.apk aligned.apk
if [[ ! -s ../debug.jks ]]; then
    keytool -genkeypair -keystore ../debug.jks -storepass android -keypass android \
        -alias debug -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=CloudMobile Local Test"
fi
java -jar "$tools/lib/apksigner.jar" sign --ks ../debug.jks --ks-pass pass:android --out arm64.apk aligned.apk
java -jar "$tools/lib/apksigner.jar" verify arm64.apk
aapt2 dump badging arm64.apk | grep -Fx "native-code: 'arm64-v8a'"
cp arm64.apk ../arm64.apk
sha256sum ../arm64.apk
