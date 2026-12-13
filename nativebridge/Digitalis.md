# Digitalis 技术参考与可选对照实验

[CloudMobile 研发路线图](../docs/roadmap.md)以 Android 17 QPR2 为主线，自主实现翻译和桥接。下文保留 Android 16 的对照实验设计，供研究组件边界和复现兼容性问题，主线构建无需引入 Digitalis。

建议先验证独立镜像。当前结论来自配置、源码和上游文档，尚无 ReDroid 实测结果。目标是让 ARM64 应用在未打应用补丁的情况下运行，并能定位翻译错误。保留 Google r07 作为对照。

## 构建与接入

1. 在独立 Linux x86_64 构建目录按[上游说明](https://github.com/DigitalisX64/digitalis/tree/android16)同步源码。开发分支 android16 基于 android16-qpr2-release，当前 [ReDroid](../README.md) 为 BP2A.250605.031.A3。保存 repo manifest -r 输出、基础镜像摘要和构建参数。两边均标 API 36 不能证明私有符号兼容。
2. 在同步后的 AOSP 根目录运行 `digitalis/docker/build-digitalis.sh` 和 `digitalis/scripts/verify-digitalis-prebuilts.sh`。检查 ELF 架构、NativeBridgeItf、SHA256SUMS。产物目录为 digitalis/dist/digitalis-prebuilts/。[构建文档](https://github.com/DigitalisX64/digitalis/blob/android16/docker/README.md)描述的是构建容器，运行时仍需 Android 产品集成。
3. 有对应 ReDroid 产品源码时优先继承 digitalis-prebuilts.mk，核对最终属性、ABI 列表与系统权限。仅有镜像时，另建实验 Dockerfile，从当前 [Dockerfile](Dockerfile) 的干净 redroid 和 memfd 阶段开始，跳过 Google overlay。按[打包脚本](https://github.com/DigitalisX64/digitalis/blob/android16/scripts/build-and-package-prebuilts.sh)及实际生成的 mk 逐项移植。对照目标系统的动态库依赖、符号版本、linker namespace、文件权限和 SELinux 日志，发现缺符号时优先对齐源码重编，避免覆盖宿主 libc 或 ART。
4. 成套安装 system/lib64 下的 libberberis_arm64.so 与 libberberis_proxy_*.so、ARM64 客体库、客体 linker64 与 app_process64、ld.config.arm64.txt、两种 runner、init 和 binfmt_misc 配置。核对最终启动属性如下，另查 ro.product.cpu.abilist64 是否包含 arm64-v8a。不要仅复制 system 目录就假定产品属性已生效。

```properties
ro.dalvik.vm.native.bridge=libberberis_arm64.so
ro.dalvik.vm.isa.arm64=x86_64
ro.enable.native.bridge.exec=1
```

## 隔离与验收

- 使用独立测试主机或可丢弃 Linux 虚拟机。ReDroid 共享内核，特权容器启动前审查 berberis.rc 对 binfmt_misc 的写入，避免与现有 ARM64 处理器冲突。分开验证 APK 内 JNI 和独立 ARM64 ELF 执行。
- 单独创建 Compose 项目、实验镜像标签、控制台端口和全新数据卷。[当前 Compose](../compose.yaml) 固定了 external 卷名，单改项目名仍会共用 /data。对照组也用新卷，保持 APK 哈希、GPU、CPU 和分辨率一致。
- 保留启动、SDK、ABI 检查，改查 zygote64 映射中的 libberberis_arm64.so，并确认测试进程无 libndk_translation.so。用上游 hellodigitalis 的 ARM64-only JNI 样例核对返回值、进程映射和日志。先过此关再测试大型应用。
- [美团](compat/meituan/README.md)先单测 sha256su0 并比对已知摘要，再用原版 libmquic.so 复测 12.71.202，核查原 PID、前台 Activity 和 SIGILL。只验证应用未退出可能遗漏后台重启。
- [淘宝](compat/taobao/README.md)复用 probe.c，改用 Digitalis 客体库和 runner，不应用 r07 的 egl.py。对照 x86_64 和 ARM64 的 glBindUniformLocationCHROMIUM 查址、位置 7、读回 RGBA (255,0,255,255) 和 GL 错误码 0。另测淘宝 10.70.10 冷启动并收集 tombstone。原实验修复查址后仍有崩溃，两项独立判定。
- 对比关键应用多次冷启动、峰值内存、CPU、崩溃及图形异常，记录原始日志。若有回归，停止实验实例，继续使用原镜像与原卷。保留实验记录，不把实验数据卷挂回原实例。
