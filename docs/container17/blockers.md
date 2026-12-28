# 阻塞与解除条件

[五轮复盘](progress.md#j26a-至-j29a-复盘) · [J29a 异常与实测依据](../../aosp/container17/diagnostic/nas/README.md#j29a-的结果与剩余阻塞) · [验收任务](milestones.md)

## 2026-12-28 启动时限修复与任务峰值

[独立主机对照](progress.md#启动时限与测试复核)复现两条路径。Launcher3 在第 44 秒确认时，第二批恢复重新计时，唤醒脚本第 60 秒退出后仍可能启包并发送唤醒。另一路在第 59 秒进入健康检查，第 61 秒仍能发布 home。[I12r 主机对照](progress.md#i12r-共享截止时间)确认共用截止时间后，第 59 秒返回成功，第 60、61 秒返回均失败。第二批时限、媒体回读、设置后进程身份和真实 stat 字段四项漏检均有回归覆盖。I12r 冷启动在首批恢复前触发 1 次任务限额，未执行唤醒。

[I12p](progress.md#i12p-同轮验收) 与 [I12q](progress.md#i12q-启动顺序复验) 分别完成 38/38 和 37/37 绑定。两轮的 31 个启动进程名相同，仅 DeviceLockController 启动次数不同。shell 获准查询 activity 并进入广播接收器，随后由系统回收空进程。未出现 capset 错误、绑定超时或 OOM。服务、桌面复拍、媒体和零限额均通过。

[I12s](progress.md#i12s-整机复验) 在同一修复镜像的新空白副本上通过，唤醒开始后 13.06 秒确认 home，38/38 绑定，复拍间隔 150.807 秒。主辅限额事件和 OOM 均为 0。[交付前复算](progress.md#交付前主机对照)的主组采样最高 501，最终峰值仍达 504/504，无法确定提前结束 PSS 采样对触限的影响。保留首轮失败，后续需跟踪任务余量。

**剩余范围**　仍有三处非致命空引用和 SystemUI 查询 tethering 被拒。本轮仅覆盖原 NAS 的裁剪镜像和私有宿主运行器。测试变更与最终提交待独立复核。完整应用集、正式控制台和 M1-11 另列。

## 2026-12-28 启动早期内存限额对照

[I12o](progress.md#i12o-延长到常规包恢复) 同轮通过资源和精确集合 MIME，主实例峰值距上限只余 3 个任务、26.215 MiB，辅助实例只余 1 个任务。39 次启动中仅 shell 未绑定。I12m 至 I12o 均未包含 shell 和 Zygote 候选。

在首个常规包恢复标记前约 150 ms，I12o 比 I12n 少 102 MiB 匿名页，SystemUI 与 Launcher3 的匿名 PSS 合计少约 84.569 MiB，文件页反而多 134.500 MiB。两轮未控制页缓存和调度，进程 PSS 与 cgroup 用量也不能直接相抵。该差异用于选择后续观察对象，尚未定位单一原因。

[I12n](progress.md#i12n-批量读取与启动阶段对照) 在首批包恢复后才触限。SystemServer 标记时的文件页比 I12m 少 171.543 MiB，双 Zygote 和 SystemServer 的文件 PSS 合计仅少 3.559 MiB。进程采样在首次非零前 6.7 秒已结束，查询窗口另增 173 次限额事件。

[I12m](progress.md#i12m-进程采样与限额时序) 容器内 root 读到有效 PSS。与 I12l 不同，首次非零出现在 Launcher3 标记后。SystemUI 标记至首次非零的 1.204 秒内，匿名页增加 101.523 MiB，文件页减少 0.129 MiB。首次五进程采样开始于非零后约 1.9 秒，无法用事后读数分配这段增量。

[I12i、I12j 原顺序对照、I12k 延迟启用与 I12l 阶段采样](progress.md#2026-12-28--issue-8-延迟启用媒体包)均保持 I12f 的服务策略和配额。四轮主实例内存 max 分别为 664、749、1260、9309 次，任务限额、OOM 和 OOM kill 均为 0。I12k 和 I12l 的首次非零事件均出现在 SystemServer 身份记录之后、媒体包启用之前。I12l 首次事件前一采样行已接近 1008 MiB，其中 `file` 约 664 MiB、`anon` 约 308 MiB、`shmem` 约 56 MiB、`kernel` 约 28 MiB。从 SystemServer 身份记录到[首次非零行](progress.md#2026-12-28--issue-8-启动早期内存构成采样)，总量增加约 136.219 MiB，`file` 增加 102.625 MiB，`anon` 增加 31.520 MiB。单次采样仍不能把增量归因到某一个进程。

只有 I12l 的上述窗口显示文件页增长为主，该轮未取得有效进程级 `smaps_rollup`。验收仍要求同一空白副本完成桌面复拍、进程及服务核验、应用绑定和精确集合 MIME，主辅两组限额和 OOM 相关事件全部为 0。

## 2026-12-28 媒体集合查询

[同版源码与运行审计](progress.md#2026-12-28--issue-8-媒体集合类型对照)排除了权限检查服务全局未发布。r2 的应用启动缓存含 `permissionmgr`，提供者仍要单独查询 `permission_checker`。I12c、I12d 各自的媒体进程先取得 activity、再被拒绝检查器，SystemServiceRegistry 返回空管理器。UID 1000 通过首道判断后仍在 ContentProvider.java:325 触发权限检查。验收须匹配媒体包、进程绑定、已发布服务查询、UID 1000 客户端审计以及唯一的预期集合类型输出。

I12e 在 I11w 原镜像上复现。I12g 用只含媒体规则的 I12f 镜像重新验证，客户端 PID 2982 的包查询和 activity 审计通过，媒体 PID 2998 取得两个已发布句柄，精确返回 `Result: vnd.android.cursor.dir/image`，服务端对应异常为 0。**UID 1000 对该图片集合的 MIME 阻塞已解除。** 本轮未验证真实条目、写操作或其他调用 UID。

I12h 再换空白副本，媒体 UID 从 10079 变为 10089，PID 2950 的两项查询仍获准，客户端 2934 取得同一集合类型。查询前后内存限额事件均为 805 次。

I12e、I12g 和 I12h 的内存限额事件分别为 769、558 和 805 次，三轮均不能计入零限额验收。I12g、I12h 均只有 shell 未绑定。候选不包含工作区的 shell 查询与 Zygote 修改，原 capset 失败仍在。保持现有能力和配额，分开核验 shell 启动与命令调用。

## 2026-12-26 历史候选

[I11t 至 I11v](progress.md#2026-12-25-至-12-26--issue-8-分批恢复与桌面复验) 中 I11v、I11y 已完成桌面验收与回收。I11u 的恢复时限不足已改为每次最多 30 秒、全程最多 60 秒。I11y 没有触发补唤醒，主实例峰值 485、任务和内存限额事件均为 0。I11x 虽到达桌面，但 `memory.events max=380`，不计入零限额验收。

- **M1-03 应用绑定**　I11y 有 37 个启动事件和 36 个匹配绑定，唯一未匹配为 shell PID 1621。相册选择器 UID 10079 仅对应 `com.android.photopicker`，版本码 37、来源 `@system`，广播 PID 2821 已绑定，未再出现 attach FATAL。I11w 的 ActivityOnly 规则已由 19 项主机绑定测试覆盖，真实修复已验证。
- **媒体探针**　I11y 的下载提供者 1433 和独立媒体提供者 2804 都已绑定。root 客户端集合类型查询退出 0，但得到 `Error while accessing provider:media` 和 `java.lang.NullPointerException`，没有预期 MIME。UID 2000 的 Docker 执行路径未能启动，I11z 又在停包完成检查处退出，仍需取得有包名的独立调用方结果，不能用进程绑定代替接口结果。
- **其他异常**　shell 的 capset 仍中止。按同版 Zygote 源码，虚拟机组请求的 SYS_NICE 超出现有能力集，不增加容器能力。统计回调和 WebView 固定文件有非致命空引用，SystemUI 查询 tethering 重复被拒。M1-10、M1-11 另行验收。

I12d 已在新空白断网目录完成调用方隔离。UID 1000 的 10 个系统包组包含 `android`，`find package` 和 `caller find activity` 审计均为允许，命令退出码为 0，但 `getType` 进入 MediaProvider 后在 `PermissionCheckerManager.checkPermission` 的空对象处抛出 `NullPointerException`。这排除了“root 调用没有 Android 包名”作为唯一原因。UID 2000 只有 `com.android.shell`，activity 查询审计被拒绝，命令退出码为 0 并在 `getContentProviderExternal` 的空对象处失败。两条路径均没有预期集合 MIME，且 `content` 的退出码不能单独作为成功判据。

同版 r2 源码显示，`ContentProvider.getType` 先调用 `PermissionCheckerManager.checkPermission`，该管理器构造时依赖 `Context.PERMISSION_CHECKER_SERVICE` 返回的 `IPermissionChecker`。当时尚未核对提供者侧的服务注册和注入链路，未据此修改镜像。

I12d 的桌面启动和回收返回 0，主实例峰值 483 个任务，任务限额事件为 0，OOM、OOM kill 和组 kill 为 0，但 `memory.events max=308`，不计入零内存限额验收。实验使用的首轮后台探针有路径匹配错误，已在同一存活实例中用修正探针完成查询，未增加 Android 启动次数。

## 2026-12-25 历史候选

[I11p 至 I11s](progress.md#2026-12-25--issue-8-提供者查询与报告复核) 中前两轮未进入桌面。I11q 原系统进程已通过阶段 1000，网络栈获准查询 netstats 并登记第四个回调，提供者权限检查及 offload 注册的已知空引用消失。未验证真实联网、BPF 数据或完整应用集。

- I11r 原 SystemUI、I11s 原 SystemServer 在任务上限事件后因创建线程失败中止。I11s 只在七包恢复前留出瞬时余量，仍发生三次任务事件。两次分别在 EGL 缓存和 libgui 回调中创建线程失败，均与 acore 的 18 个线程同现。[I11t](progress.md#2026-12-25-至-12-26--issue-8-分批恢复与桌面复验) 分开恢复各包，末包完成后再检查余量。重启后 ConnectivityServiceInitializer 拒绝重复注册，不能靠接受替换进程通过。
- 首次唤醒后再次休眠的恢复路径已通过双端主机模拟，真实冷启动尚无成功回执。继续要求 150 秒复拍、五个原进程、零任务限额事件、零 OOM 和零 OOM kill。
- [历史报告的后台写入](../../aosp/container17/diagnostic/nas/README.md#报告后台执行的证据)已有事件、线程和成品时间证据，未读取正文。I11o 及 I11p/q 的 shell 原生异常仍未解决。M1-10、11 保持独立待验收。

## 2026-12-20 历史基线

**M1-03 的整机主验收已在 [I11o](progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收) 通过。** 现行配额（合计 2 核、1 GiB、512 个任务）下，空白数据 63 秒到 Launcher3，215/216 秒复拍；峰值 498 个任务、任务上限事件 0；内存峰值 969,576,448 字节、限额事件 0；OOM 与 kill 0。五进程身份、首末网络管理存活、netd 与 dnsresolver 同属 PID 368、四项 Framework 服务归原 SystemServer 566、用户 0 解锁与 Keystore allow=1 都通过；`boot.log` 的 Java `FATAL EXCEPTION` 为 0；另有 1 次 `com.android.shell` native `JNI FatalError`（见下）。

本轮为空白一次性实例停用了 12 个非必需包：6 个承载 9 个 `PRE_BOOT_COMPLETED` 接收者的包和 `photopicker`（共 7 个）在 `sys.boot_completed` 15 秒后恢复；`com.android.inputmethod.latin`、`com.android.cellbroadcastreceiver`、`com.android.nfc`、`android.ext.services`、`com.android.keychain` 保持停用。`libbinder` 显式 Binder 线程上限降到 4；`app_queries.h` 放行了已核对身份的 `activity`、`uri_grants`、`device_lock`、`device_policy` 查询；另列了 UID 1027、2000 的单包条目，但实际 UID 门只路由 1001、1068、1073，未验证。因此这次通过不代表完整应用集。

仍待收尾的事项：

- **崩溃报告** 主机排队候选与 `test_nas_dropbox.py` 通过；I10v 与 I11j 只有 `system_app_crash` 元数据（I11j 为 2,556、2,203、2,545 字节），未读正文；“后台处理完成”未单独核验。I11o 未产生报告文件。
- **M1-10 控制台** 正式链路、按键、软键盘和文字回读未验收；本轮通过前输入法保持停用。
- **M1-11** 同一镜像两份空白数据重复 07、08 并复验 09、10 未做；I11m 与 I11o 是不同候选。
- **M1-01** 共享 Linux 上另一版离线 DNS 诊断库的运行时路径仍未验收。
- **完整应用集** 非必需组件与 `com.android.contacts`、`com.android.providers.media.module` 的完整功能结果尚未逐项复测；快速搜索、联系人和 `android.process.media` 已在本轮启动，未观察到 Java 致命异常。
- **com.android.shell** I11o 的 `boot.log` 有 1 次 native `JNI FatalError`（`capset` EPERM）SIGABRT，随后 attach 失败并按 start timeout 回收；I11j、I11m 也有同样两条记录。它不影响 `--check` 判据；所以“致命异常 0”只覆盖 Java 层。
- **UID 1027、2000** `app_queries.h` 已列单包条目，但 I11o 实际运行的 `ServiceManager.cpp` UID 门只路由 1001、1068、1073，未验证这两项。

上段是裁剪配置下的单次通过。下表保留到 2026-12-19 的分项证据和排查线索；当前状态见[本页顶部](#2026-12-28-shell-绑定已通过单轮验证)。

## 当前阻塞与复验思路

[联测台账](progress.md#nas-断网闹钟与应用联测)记录应用分阶段验证的累计轮次。按[任务授权](../development/agent-workflow.md#docker-适配的任务授权)保留现有宿主权限、原镜像与生产实例。

| 任务 | 分阶段证据 | 处理与复验思路 |
|---|---|---|
| M1-03 · 系统服务 | J50c 和 J51a 均到达阶段 1000，DropBox 的重复异常降到 0。I10c 与 I10d 原 SystemServer 保留防火墙拒绝警告并完成网络管理就绪。I10i 复验真实网络栈登记回调，采用合并修剪后完成阶段 1000，随后原 SystemServer 在等待快捷方式位图保存时创建线程失败。I10l 早期 dump 报告 netd 存活，随后原 Launcher3 与原 SystemServer 的主题初始化出现线程创建失败 | 快捷方式位图等待候选通过主机行为对照，I10n 整机仍达任务上限。I10p 原服务和桌面进程有启动记录，未取得整机退出栈。I10q、I10r 均复现写应用崩溃报告导致原 SystemServer 创建线程失败。I10s 确认 `system_app_crash` 入队并到达 DropBoxManagerService，回收前未核实文件。I10t 在音频注册等待中提前退出。I10u 检查到 DropBox 目录存在但无 `system_app_crash` 文件，且没有该轮入队记录。I10s 和 I10u 均复现用户 0 解锁时 `IKeystoreAuthorization.onDeviceUnlocked` 在 Binder 分派前被拒，原 SystemServer 随后因 SecurityException 退出。首次空通知返回拒绝码 6，密钥导入、初始化与解密成功后的派生密码通知仍为 allow=0。同版 LockSettingsService 源码确认调用发送派生密码；I10v 首轮通过早期网络检查后主 cgroup 消失，复核确认误用了旧头文件。修正后第二轮确认生成一份 5,225 字节的 system_app_crash 文件，仅验元数据。运行态探针确认 164 字节派生通知的环境、UID、原进程身份、同步回复及对象数检查通过，但 32 与 64 字节前缀形态均不匹配，[I10w](progress.md#2026-12-18--m1-03-服务就绪与应用绑定) 分项布尔探针已通过增量编译与镜像回读，前两轮主 cgroup 在清理前消失，第二轮的日志观察器依赖早期网络检查成功，未能启动。第三轮与 I10x 提前采集，均只见空通知，未取得派生通知字段。复核四轮，均在按需启动 stats 的尝试后见 servicemanager 收到 SIGABRT，随后 init 终止了双 Zygote 和原 Keystore。重启的 Keystore 反复中止，触发关键服务保护。缺少原生栈，尚不能确定创建线程失败是直接原因。锁定版本 statsd 未声明按需启动接口，I10y 已封装只改此项的候选，整机效果待查。I10y 未见 stats 按需启动及 servicemanager 中止。派生通知匹配 32 字节形态，用户 0 解锁。随后原主 Zygote 创建 JIT 线程失败，替换进程重复注册网络回调不能作为首因。I10z 缺少 HWUI 要求的第二个队列，撤下该图形对照。I11a 开机后 ManagedProvisioning 和原系统进程的报告线程均创建失败，早期排队规则不覆盖该时段。I11b 的原进程开机后重复该故障。I11c 的精确绑定主机用例由 3 项失败转为通过，待确认真实应用启动。I11c 实测 DocumentsUI 查询恢复，单包 Contacts 尚无运行样本。原进程在 acore 创建线程失败后的报告路径退出。I11d 单队列仍复现同一退出链。I11e 的默认 Binder 线程池上限降为 2 后，多进程默认池降至 3 个线程，原系统进程仍按显式 31 使用 17 个 Binder 线程。开机后 DocumentsUI 创建线程失败，原系统进程在报告路径再次退出。I11f 中默认池降为 1 且显式上限截为 8 后，原系统进程 Binder 线程由 17 降为 9、全实例由 89 降为 70，但开机完成后 Settings 四个进程启动即退出，快捷搜索、锁屏控制器和原系统进程主线程在广播阶段创建线程失败。冷启动后另核对网络末次存活、DNS 与 netd 持续同属原进程、WebView、IStoraged 和桌面统计回调 |
| M1-03 · 其他进程 | J50c 和 J51a 各有 8 类进程、15 个 PID 在 attachApplication 时出现 IActivityManager 空引用。按启动和审计 PID 交叉核对，10 个应用 PID 及电话、SE、网络栈的 5 个 PID 均各有两次 activity 拒绝 | I4a、I4b 和 I6a 退出样本均有 25 个其他 PID 出现致命异常，I6b 有 27 个，I8a 和 I8b 分别有 26 和 25 个，I9a 和 I9b 分别有 25 和 27 个。[复核](progress.md#2026-12-17--m1-03-服务就绪与应用绑定)确认 I9a、I9b 全部 Java 致命异常 PID 各有两次 activity 拒绝及 attachApplication 空引用。另各有一个媒体进程在 Zygote 准备 /mnt/pass_through/0 时中止，I10a 复现两种异常。更早集成样本未逐个关联。分别核对必要依赖及包身份。进程名只用于诊断，保留共享 UID 拒绝、实时目录属主和已发布服务检查 |
| M1-10 · 输入法 | J47a 缺显示事件句柄，J48c 缺图形分配器。J49a 输入法只启动一次，原 Launcher3 为输入法客户，已绑定，窗口不可见 | 在隔离输入框核对调出键盘、输入和回读。绑定成功不能证明输入有效 |
| M1-06 · 运行余量 | J51b 在开机后出现任务上限事件，原系统进程退出。J52a 降低广播并发后峰值 510。[集成版](progress.md#nas-离线集成镜像) I4a、I4b、I4c 主容器峰值分别为 500、494、488，缺少辅助容器的配额和峰值复核。I5a 的辅助容器触发任务限额 65 次，I6a 改为一次报告后事件归零，峰值仍高于其配置 1 个任务 | I6 包内启动器分别为主容器和工具副本分配 504、8 个任务，并核验实际峰值。I9a 至 I9c 主实例任务峰值分别为 500、500、491，辅助容器均为 6。I10i 至 I10o 峰值均为 504，分别有 6、2、4、2、3、3、4 次任务上限事件，均无 OOM 或 kill。I10m 峰值包括 SystemServer 176 个、SystemUI 65 个、Settings 和 Launcher3 各 29 个线程。I10o 五个图形进程均采用单工作线程，整机仍触及任务上限。I10p 主 cgroup 消失前最后采到 504 个任务和至少 5 次上限事件，缺末次内存事件。峰值仍有 9 个 JIT 工作线程和 8 个堆分析监听线程。I10q 峰值附近堆分析监听线程为 0，仍发生两次任务上限事件。I10r 叠加单 SwiftShader 工作线程仍发生三次上限事件。I10s 峰值 504 个任务、四次上限事件。I10u 峰值 506 个任务、两次上限事件。两轮均无 OOM 或 kill。I10t 在音频阶段提前退出，任务限额事件 0，内存限额事件 159 次，OOM 和 OOM kill 均为 0。I10v 首轮峰值 504、至少七次任务上限事件，主 cgroup 提前消失，缺末次内存事件；第二轮峰值 504、三次限额事件，内存限额事件 343 次，无 OOM 或 kill。两轮资源已回收。I10w 首轮监视器记录峰值 506 个任务、至少两次限额事件，缺末次内存事件。第二轮最后完整采样任务峰值 504、任务限额事件 4 次、内存限额事件 6367 次，采样时 OOM 与 kill 为 0。主机模拟已补测目录身份与不完整计数。I10w 第三轮与关闭 ANGLE 并行编译、链接子任务的 I10x 峰值均为 504、任务上限事件各 3 次，最后完整读数内存限额事件分别为 501、67 次，OOM 和 kill 为 0，缺终值。I10y 峰值 508、任务限额事件 3 次，android.ext.services 和原主 Zygote 先后创建线程失败，后者栈指向 Jit::PostZygoteFork。待用单独的 HWUI 配置复核图形线程开销。I10z 未完成开机，峰值 488 不能代表桌面期的资源需求。I11a 缺少生成头，附加对照库的构建标识发生变化，已核实仅该标识的 16 字节有变化，原始缓存重链完全一致，待实测 I11a。I11a 任务峰值 504，限额 17 次。原系统进程达 190 个线程，另有 acore 等进程新增开销。I11b 同候选峰值 507、限额 9 次，1 个 JIT 工作线程，仍需为应用和报告线程留出余量。I11c 继续触及上限，峰值 504、6 次限额事件。I11d 单队列并发对照未解除峰值。I11e 峰值 504、任务限额事件 4 次，原系统进程峰值 190 个线程、17 个 Binder 线程；默认池降低后仍触达上限，下一步压低显式池上限与剩余默认池。I11f 峰值 504、任务限额事件 3 次，原系统进程 183 个线程、9 个 Binder 线程；下一步压缩每进程固定线程（权限控制器线程池、渲染与追踪线程、ART 守护线程）并核对广播阶段的进程峰值。继续保留现行配额和零任务上限事件的验收要求 |

J46a 的[桌面联测](../../aosp/container17/diagnostic/nas/README.md#j46a-亮屏与桌面)已解除备用闹钟分发和 SystemUI 启动阻塞。原系统进程、双 Zygote、SystemUI、Launcher3 的身份一致。解锁前后桌面数据目录编号相同，前台窗口与截图均已核对。

## 后续验收

- **M1-05 · ART** J46a、J50c 和 J51a 核对 114 包、115 条结果通过。公开[进度解析器](../../aosp/container17/diagnostic/artd.py)校验包数、结果状态和异常，未按文件与 ABI 逐项比对。后续复现需独立排除同一包下的重复或遗漏。原系统进程末次事件样本在 J50c 未见丢弃计数，J51a 仍有 45 条。
- **M1-06、07 · lmkd** 在离线 PSI 模式不启动 BPF 监听。J46a 原进程三次查询均返回 0。内存峰值 1 GiB，锁屏报告存储不足，仍需验证内存压力及存储容量。
- **M1-07 · 冷启动**　历史十次失败。I3a 自动到达桌面后，I4a 实测产品指纹及三项开机动画属性，拒绝仅凭开机标志判断成功。无驱动状态读取和双路闹钟实收在此前分阶段验证。
- **M1-08 至 10 · 桌面**　I7c 首次上滑未生效，10 秒的窗口超时后休眠。I8 在发出请求后仍可能因窗口变化而误上滑。I9 在执行方收到请求后再由系统用户核对状态，确认早于复查或超过 250 毫秒时跳过，最多发出三次请求。独立主机模拟在确认后 5 毫秒才切到桌面，仍可能执行已确认的手势。采样和输入之间存在短暂间隔。重复上滑只在主机模拟中验证，实机覆盖见[台账](progress.md#nas-离线集成镜像)。J48c 在独立分阶段副本验证图层。J51b 临时命令通道验证滑动、点击和键盘显示。正式控制台、按键与文字回读仍待验收。

NAS 的 DNS 助手与共享 Linux 的代理诊断库是两种实现。前者已验证离线拒绝及 Binder 归属，后者的容器内开表错误与代理行为仍待独立复核。旧机上 ART 路径错误和 PID 限额事件保留为历史记录。
