#!/bin/bash
# Run from a verified Android source root with the device overlay installed.
set -eo pipefail
: "${OUT_DIR:?Set OUT_DIR to out/container17}"
[[ "$OUT_DIR" == out/container17 && -f device/cloudmobile/cloudmobile_x86_64/BoardConfig.mk ]]
export OUT_DIR
source build/envsetup.sh
lunch cloudmobile_x86_64 cp4a userdebug
[[ "$TARGET_PRODUCT" == cloudmobile_x86_64 && "$TARGET_BUILD_VARIANT" == userdebug ]]
m -j"${JOBS:-6}" systemimage vendorimage productimage systemextimage
