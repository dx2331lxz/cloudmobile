# Android 17 预编译参考环境

## 当前状态

2026-12-13 已在 Linux 主机的独立 SSD 上安装 Google Android Emulator SDK 37.2 x86_64 镜像，并在 KVM 中启动。下载包由 `downloads.lock` 固定并校验 SHA-256。容器 `cloudmobile-android17-android-1` 当前健康，模拟器控制台仅绑定 `127.0.0.1:8817`。原 Android 16 ReDroid 服务与数据卷未改动。

设备实际报告以下版本信息。

| 属性 | 当前值 |
|---|---|
| Android / SDK | Android 17，API 37，完整 SDK 37.2 |
| 构建号 | `CP41.260831.015` |
| 安全补丁 | 2026-10-05 |
| 系统镜像 | Google APIs x86_64，16 KB 页大小变体，镜像修订 r07 |
| 主 ABI | `x86_64` |
| ABI 列表 | `x86_64,arm64-v8a` |
| Native Bridge | `libndk_translation.so`，`ro.enable.native.bridge.exec=1` |
| 分辨率 | 720×1280，320 dpi |

本环境用于立即开展 Android 17 上的原型测试，无需先完成整套 Android 源码编译。它与已锁定的 QPR2 源码基线存在差异。计划中的源码构建为 `CP4A.261205.010`，安全补丁为 2026-12-05。当前预编译镜像的构建号和安全补丁较早，版本差异需要在进入发布验收前处理。

## ARM64 探针结果

ARM64-only 测试 APK 在该 x86_64 镜像中完成冷启动。PackageManager 选择 `arm64-v8a`，系统进程映射同时出现 `libarmprobe.so` 和 `/system/lib64/libndk_translation.so`，JNI 函数返回 `6 × 7 = 42`。应用包 `dev.cloudmobile.probe` 未包含 x86_64 原生库。

这项结果验证了镜像自带的 Google Native Bridge 路径，可作为当前工作流和应用测试基线。自研翻译引擎尚未接入，不能据此判断它的兼容性。解码器、解释器、JIT 和测试 APK 可独立构建。若要让 Android Zygote 通过 Native Bridge 加载自研库，还需要做系统集成，最终可能需要包含对应配置和库的自定义系统镜像。

本次测试 APK 的 SHA-256 为 `d27d00c8bd5ef1de87673da2cfea26680eb15d62b7a29671a254aaf0511538aa`。重新生成测试密钥后摘要会变化。Linux 工作区保留了以下私有产物和记录。

```text
$ANDROID17_DIR/probe/
$ANDROID17_DIR/evidence/arm64-probe-rebuilt.txt
```

## 重建 ARM64 测试 APK

这只编译 JNI 测试库和 APK，不会编译 Android 系统。Linux 主机需要可访问已同步 AOSP 树中的 JDK、Clang 和 SDK 工具。在项目根目录执行，将 `BASE` 改为[第一阶段](../aosp/README.md)的独立工作区。

```bash
export BASE=/path/to/dedicated/aosp17
export ANDROID17_DIR="$BASE/prebuilt17"
export AOSP_ROOT="$BASE/reference-a/src"
./prebuilt17/probe/build.sh "$ANDROID17_DIR/probe"
```

`build.sh` 使用 AOSP 树中的 `clang-r596125`、JDK 21 和 Android SDK 37.2 工具生成 16 KB 对齐的 `arm64-v8a` 共享库，并验证 APK 签名和原生 ABI。首次构建会在输出目录生成本地测试签名密钥。

构建后，可通过运行中的容器安装和启动 APK。

```bash
docker cp "$ANDROID17_DIR/probe/arm64.apk" cloudmobile-android17-android-1:/state/arm64-probe.apk
docker exec cloudmobile-android17-android-1 /sdk/platform-tools/adb -s emulator-5554 install -r /state/arm64-probe.apk
docker exec cloudmobile-android17-android-1 /sdk/platform-tools/adb -s emulator-5554 shell am start -W -n dev.cloudmobile.probe/.ProbeActivity
```

测试完成后，logcat 的 `CloudMobileProbe` 标签应显示 JNI 结果。要确认共享库映射，可在隔离的模拟器上临时执行 `adb root`，查看应用进程的 `/proc/<pid>/maps`，采集完成后运行 `adb unroot`。这项诊断不应在 Android 16 正式环境执行。
