# 0006 · 独立的 Android 17 x86_64 容器产品

状态为已采纳。2026-12-14 负责人确认产品方向，具体补丁待验证。

## 背景

目标是让 Android 17 共享 Linux 宿主内核。现有 SDK 模拟器供翻译引擎原型使用，Cuttlefish 产品依赖虚拟设备。两者的启动验证不能证明容器可用。

## 决定

在锁定的 Android 17 QPR2 基线上独立维护容器产品和输出目录。
对照 [ReDroid 构建流程](https://github.com/remote-android/redroid-doc/tree/master/android-builder-docker) 评估 init、挂载、Binder、HAL 和 SELinux 的适配。先验证 x86_64 原生启动，再验证 ARM64 翻译。各实例使用独立数据卷。

## 备选与代价

重组模拟器镜像可以减少初次编译量，但需要处理虚拟硬件依赖和版本差异。独立产品需要初次全量构建及后续增量调试，能单独版本化补丁。回退时停用新产品，继续使用原有 Android 16 与模拟器环境。

## 复审条件

若宿主缺少 Binder 支持、产品需要放宽宿主隔离或上游提供可复现的同基线产品，重新评估。验收见[构建说明](../../aosp/container17/README.md)。
