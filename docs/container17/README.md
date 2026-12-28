# Android 17 容器化进度

**2026-12-28 · Issue #8 启动时限修复与整机复验**　[启动和唤醒脚本](../../aosp/container17/desktop/README.md#启动)共用从 welcome.sh 启动起算的 60 秒。主机复现的两条超时路径已修复，四类漏检反例均能检出。启动与唤醒 37/37。第 59 秒返回的桌面检查成功，第 60、61 秒返回均被拒绝。[交付前主机对照](progress.md#交付前主机对照)另验第 55 至 60 秒才恢复任务余量的六组边界，均未误报桌面成功。

**M1-03 整机结果**　[I12s](progress.md#i12s-整机复验) 在原 NAS 的新空白断网副本上第 113 秒通过桌面检查，复拍间隔 150.807 秒。唤醒开始 13.06 秒后确认 home。启动和绑定 38/38，五个原进程、服务与网络、用户 0 解锁、Keystore、媒体集合 MIME 和回收通过。主辅任务和内存限额事件、OOM 均为 0。累计完整冷启动 100 次、集成 90 次、分阶段 37 轮。

**资源与范围**　[I12r](progress.md#i12r-共享截止时间) 在首批恢复前触发一次任务限额并中止，资源已回收。I12s 提前结束可选进程采样，主实例峰值仍达 504/504，重复启动存在触限风险。两轮均使用五包持续停用的裁剪镜像和私有宿主运行器。此前独立核实的 [I12p](progress.md#i12p-同轮验收) 和 [I12q](progress.md#i12q-启动顺序复验) 使用旧脚本。本轮测试变更和最终提交待独立复核。M1-10、M1-11 另列。见[阻塞记录](blockers.md)。

## I12m 至 I12o 内存对照

以下三轮均使用修改前的 I12k 镜像，仅 shell 未绑定。I12o 为其中唯一同轮通过资源与集合 MIME 的样本。

| 空白副本 | 有效进程 PSS 记录 | 首次内存限额 | 查询前 → 查询后 → 最终 max |
|---|---:|---|---:|
| [I12m](progress.md#i12m-进程采样与限额时序) | 169 | Launcher3 标记后，首包恢复前 | 933 → 933 → 933 |
| [I12n](progress.md#i12n-批量读取与启动阶段对照) | 762 | 联系人恢复标记后，媒体启用前 | 14 → 187 → 187 |
| [I12o](progress.md#i12o-延长到常规包恢复) | 943 | 全程未触限 | 0 → 0 → 0 |

## I12e 至 I12l 对照

[I12i、I12j 原顺序对照与 I12k 延迟启用](progress.md#2026-12-28--issue-8-延迟启用媒体包)均通过集合 MIME，仍触发内存限额。[I12l](progress.md#2026-12-28--issue-8-启动早期内存构成采样) 在 SystemUI 标记前即触限。该轮探针缺少 `image.id`，未执行 MIME 查询。I12m 起在启动前复制并核验该文件。

[I12e 至 I12h 对照](progress.md#2026-12-28--issue-8-媒体集合类型对照)复现了媒体提供者查询 `permission_checker` 被拒。I12f 仅替换服务管理器，I12g、I12h 均通过集合 MIME，内存限额事件分别为 558、805 次。

## I11w 至 I12d 历史基线

[补录 I11w](progress.md#2026-12-26--issue-8-独立调用方与-shell-启动) 后，I11w 的内存限额事件为 462 次。[I11x、I11y](progress.md#2026-12-26--issue-8-相册选择器与集合类型) 使用 I11w 候选重复冷启动。I11y 在 72 秒到 Launcher3，223、225 秒复拍，相册选择器 PID 2821 绑定，独立媒体模块 PID 2804 绑定，五个原进程和网络检查通过。主实例峰值 485 个任务，任务限额、内存限额、OOM 和 kill 事件均为零。I12d 以新空白目录完成桌面检查和调用方隔离，主峰值 483 个任务，任务事件为 0，但 `memory.events max=308`，不计入零内存限额验收。临时运行资源已回收。I11x 因 `memory.events max=380` 不计入零限额验收。I11z 在停包完成检查处退出，未进入桌面或 MIME 探针。

相册选择器已在 I11y 真实冷启动中绑定且未再出现 attach FATAL。I12d 已取得有包名的 UID 1000 独立调用方，包组和服务审计通过，但集合类型查询仍在服务端 `PermissionCheckerManager` 空对象处失败。UID 2000 的调用方审计仍被拒绝，shell 的 capset EPERM 也仍存在。见[阻塞记录](blockers.md)。

## I11o 历史基线

[I11o](progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收) 在现行配额（合计 2 核、1 GiB、512 个任务）下，用独立空白数据和断网副本完成一次 `--check`：63 秒自动到达 Launcher3，215/216 秒复拍；主实例峰值 498 个任务、任务上限事件 0；内存峰值 969,576,448 字节、内存限额事件 0，无 OOM 或 kill。两次 720×1280 截图、首末网络管理存活、五个原进程身份、用户 0 解锁与 Keystore 派生通知 allow=1 均通过。netd 与 dnsresolver 同属 PID 368；activity、network_management、netstats、connectivity 归原 SystemServer 566；`CM17Net listeners=4`。`boot.log` 的 Java `FATAL EXCEPTION` 为 0；另有 1 次 `com.android.shell`（2000）的 native `JNI FatalError`（`capset` EPERM）SIGABRT，随后 attach 失败、按 start timeout 回收。

这轮为空白一次性实例做了启动负载裁剪：先停用 6 个承载 9 个 `PRE_BOOT_COMPLETED` 接收者的包和相册选择器，加输入法、legacy 小区广播、NFC、扩展服务、Keychain，共 12 个包；其中 7 个在 `sys.boot_completed` 15 秒后恢复，其余 5 个保持停用。`libbinder` 显式 Binder 线程上限收至 4；`app_queries.h` 放行了空白启动期间已核对身份的已发布服务查询，包括多个 boot receiver 的 `activity`、`uri_grants`、`device_lock`、`device_policy`。`app_queries.h` 里另列了 UID 1027、2000 的单包条目，但 I11o 实际运行的 `ServiceManager.cpp` 的 UID 门只路由 1001、1068、1073，这两项没有整机证据。因此 I11o 只覆盖这次空白断网实例和裁剪后的启动负载，不代表完整应用集、M1-10 正式控制台交互或重复稳定性。

此前 I10c 至 I11f 的过程见[台账](progress.md#2026-12-18-至-12-19--m1-03-服务就绪与应用绑定)。I11f 仍以 504 个任务、3 次任务限额事件和原 SystemServer 退出结束。

## 集成镜像历史结果

12 月 16 日 21:30 [I9 三轮](progress.md#nas-离线集成镜像) 均从空白数据自动到达 Launcher3。启动 Android 后用时 61、105、55 秒，含准备约 92、177、86 秒。两轮复拍、同机归档重载与普通前台 Ctrl+C 回收通过。两版 Bash 的回收模拟和 255 项公开测试通过，3 项缺私有输入跳过。独立主机对照核实了[上滑时序限制](blockers.md)。

集成版已在同一 NAS 上验证镜像导出、重新加载、从空白数据自动到达 Launcher3 和停止回收。截至 I11o，完整冷启动 73 次，集成 63 次，分阶段 37 轮。

用户数据仅在本次实例存在。I11o 在同一通过轮核对了首末网络管理存活、netd/dnsresolver 同属原进程、四项 Framework 服务归原 SystemServer 及 150 秒复拍。完整应用集、签名、持久化和正式控制台交互仍待验收，详见[剩余阻塞](blockers.md)。

| 里程碑 | 当前证据 | 验收缺口 |
|---|---|---|
| M0 构建基础 | 有历史镜像 | 干净环境复现 |
| M1 离线桌面 | [I12s](progress.md#i12s-整机复验) 通过裁剪配置下的服务、全部启动绑定、桌面复拍、集合 MIME 与资源检查 | 独立复核时限修复和回归测试，跟踪任务峰值。完整应用集、正式控制台和重复验收另列 |
| M2 可用系统 | 离线原型 | 联网、原生应用、持久化 |
| M3 标准容器 | 有资源限制实验 | 一键部署和双实例隔离 |
| M4 ARM64 应用 | 仅模拟器对照 | 自有容器验证 |
| M5 产品化 | 已有主机回归 | 跨环境、安全与恢复 |

[完整任务树与验收](milestones.md) · [实验台账与更新](progress.md) · [阻塞](blockers.md) · [12 个模块](components.md) · [启动依赖](architecture.md) · [技术债](technical-debt.md) · [环境](environments.md)
