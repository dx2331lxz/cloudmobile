# Android 17 容器化进度

**2026-12-20 · M1 离线桌面 · 系统服务就绪与离线桌面验收通过**

[I11o](progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收) 在现行配额（合计 2 核、1 GiB、512 个任务）下，用独立空白数据和断网副本完成一次 `--check`：63 秒自动到达 Launcher3，215/216 秒复拍；主实例峰值 498 个任务、任务上限事件 0；内存峰值 969,576,448 字节、内存限额事件 0，无 OOM 或 kill。两次 720×1280 截图、首末网络管理存活、五个原进程身份、用户 0 解锁与 Keystore 派生通知 allow=1 均通过。netd 与 dnsresolver 同属 PID 368；activity、network_management、netstats、connectivity 归原 SystemServer 566；`CM17Net listeners=4`；`boot.log` 应用致命异常 0。

这轮为空白一次性实例做了启动负载裁剪：先停用 7 个 `PRE_BOOT_COMPLETED` 接收者所在包和相册选择器、输入法、legacy 小区广播、NFC、扩展服务、Keychain，共 12 个包；其中 7 个在 `sys.boot_completed` 15 秒后恢复，其余 5 个保持停用。`libbinder` 显式 Binder 线程上限收至 4；`app_queries.h` 放行了空白启动期间已核对身份的已发布服务查询，包括多个 boot receiver 的 `activity`、`uri_grants`、`device_lock`、`device_policy`，以及 UID 1027、2000 的单包绑定。因此 I11o 只覆盖这次空白断网实例，不代表完整应用集、M1-10 正式控制台交互或重复稳定性。

此前 I10c 至 I11f 的过程见[台账](progress.md#2026-12-18-至-12-19--m1-03-服务就绪与应用绑定)。I11f 仍以 504 个任务、3 次任务限额事件和原 SystemServer 退出结束。

**集成镜像** 12 月 16 日 21:30 [I9 三轮](progress.md#nas-离线集成镜像) 均从空白数据自动到达 Launcher3。启动 Android 后用时 61、105、55 秒，含准备约 92、177、86 秒。两轮复拍、同机归档重载与普通前台 Ctrl+C 回收通过。两版 Bash 的回收模拟和 255 项公开测试通过，3 项缺私有输入跳过。独立主机对照核实了[上滑时序限制](blockers.md)。

集成版已在同一 NAS 上验证镜像导出、重新加载、从空白数据自动到达 Launcher3 和停止回收。截至 I11o，完整冷启动 73 次，集成 63 次，分阶段 37 轮。

用户数据仅在本次实例存在。I11o 在同一通过轮核对了首末网络管理存活、netd/dnsresolver 同属原进程、四项 Framework 服务归原 SystemServer 及 150 秒复拍。完整应用集、签名、持久化和正式控制台交互仍待验收，详见[剩余阻塞](blockers.md)。

| 里程碑 | 当前证据 | 验收缺口 |
|---|---|---|
| M0 构建基础 | 有历史镜像 | 干净环境复现 |
| M1 离线桌面 | [I11o 整机 `--check`](progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收) 通过：桌面、150 秒复拍、五进程身份、网络归属和零任务限额。[集成版](../../aosp/container17/desktop/README.md)另有 I9 三轮历史证据 | 完整应用集、控制台交互、重复验收 |
| M2 可用系统 | 离线原型 | 联网、原生应用、持久化 |
| M3 标准容器 | 有资源限制实验 | 一键部署和双实例隔离 |
| M4 ARM64 应用 | 仅模拟器对照 | 自有容器验证 |
| M5 产品化 | 已有主机回归 | 跨环境、安全与恢复 |

[完整任务树与验收](milestones.md) · [实验台账与更新](progress.md) · [阻塞](blockers.md) · [12 个模块](components.md) · [启动依赖](architecture.md) · [技术债](technical-debt.md) · [环境](environments.md)
