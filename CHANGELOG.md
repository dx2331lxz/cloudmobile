# 变更记录

## 未发布

- 修复 [Android 17 离线桌面](aosp/container17/desktop/README.md)在 SystemUI 或 Launcher3 绑定后首次进程查询未命中时，可能接受超过 90 秒预算的重试结果并写出身份的问题。
- [Android 17 离线桌面](aosp/container17/desktop/README.md)在 Launcher3 前台确认后再启用媒体提供者和相册选择器。第二批恢复与唤醒共用 60 秒时限，超时后停止启包和输入，丢弃过期的桌面检查结果。
- Android 17 NAS 离线容器在现行配额下完成一次空白数据 `--check` 冷启动：63 秒到达 Launcher3，215/216 秒复拍，峰值 498 个任务、零任务限额、零 OOM。扩大 `app_queries.h` 的已发布服务放行范围，降低显式 Binder 线程上限，并在空白一次性实例启动时停用 12 个非必需组件。范围与证据见[进度记录](docs/container17/progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收)。
- [Android 17 离线集成镜像](aosp/container17/desktop/README.md)首次从空白数据自动启动至 Launcher3。增加私有归档、启动回收入口及分开的桌面和进程健康检查。修复开机属性残留导致的误判。
- [Android 17 离线副本](aosp/container17/diagnostic/nas/README.md)验证双色图层和移除恢复，核对 LatinIME 与 Launcher3 绑定。限制早期 DropBox 递归上报，将断网副本的日志队列与 r2 对齐，并提供可单独检查的[启动参数](aosp/container17/diagnostic/nas_profile.py)。
- 修复 [Android 17 NAS 离线测试](docs/container17/README.md)中备用闹钟的监听器分发和无驱动状态读取。J46a 首次通过分阶段启动，原 SystemUI 和 Launcher3 保持运行，空白锁屏上滑后进入桌面。正式控制台交互仍待验收。
- 增加 [Agent 知识分级与纠错规范](docs/knowledge/README.md)，在协作指南和 PR 模板中明确证据追溯、独立审查及负责人最终确认要求。
- 增加[分级任务流程](docs/development/agent-workflow.md)、五项项目技能和[任务交接模板](docs/development/handoff.md)。在 Issue 和 PR 中分别记录决策等级、测试等级与审查提交。
- 允许 Agent [按目标自主开发](docs/adr/0007-agent-autonomy.md)，L2、L3 无需先建 Issue 或逐项确认方案。普通本地调试取消次数门槛。
- [Docker 隔离实验按任务授权](docs/adr/0008-docker-workflow.md)。在指定环境和资源范围内可自主调整容器内权限、增量构建、反复启停、验证并回收本任务的临时资源。保留实验计数，取消固定次数上限。独立设备操作和完整 AOSP 构建等高成本操作仍限五次。
- 增加只读知识检索及回归测试。历史观察、假设和失效记录需要显式检索。

## v0.0.1 · 2026-12-13

[工程基础里程碑](https://github.com/dx2331lxz/cloudmobile/milestone/1) · [任务 #1](https://github.com/dx2331lxz/cloudmobile/issues/1)

### 新增

- 纳入 Android 17 的 AOSP 固定清单、参考构建脚本、预编译环境和 ARM64 JNI 探针。保留 Android 16 部署入口及应用兼容性实验。
- 建立 C++20、CMake、Ninja 和 GoogleTest 主机测试，提供调试与内存检查预设。
- 增加控制台和仓库回归测试、统一测试入口、GitHub Actions、Issue 和 PR 模板。
- 记录模块边界、架构决策、开发流程、AI 协作约定、验证矩阵和版本计划。

### 已知限制

本次交付范围为工程基础。Android 17 完整 AOSP 构建仍受内存限制。已验证的 ARM64 探针使用 Google 自带的桥接库。自研翻译引擎尚未开发。美团与淘宝的应用兼容性限制见[项目说明](README.md)。
