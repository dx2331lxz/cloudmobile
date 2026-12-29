# Android 17 r2 离线桌面镜像

这个 x86_64 userdebug 实验镜像面向已验证的 NAS。镜像包含 Android init、服务配置、40 个解包的 APEX、软件显示、离线服务和桌面。每次启动都使用新的空白数据，退出即销毁。不要向它导入真实用户数据或给它开放网络。

## 启动

在已获授权的 NAS 上使用本机 Docker、Bash、Python 3、GNU 工具和 UID 1000 的 Docker 用户。从本仓库取脚本时，先将 `desktop` 指向本目录的绝对路径，`image` 设为已核验的本地完整镜像 ID，包含 `sha256:` 前缀。在私有目录中执行。

```bash
umask 077
cd "$(mktemp -d)"
bash "$desktop/run.sh" "$image"
```

保持前台运行。出现 `Desktop ready` 时，启动器已读取真实桌面焦点。用 Ctrl+C 或在另一终端执行启动器输出的 `docker stop` 命令。不要单独重启已停止的容器。再次运行同一命令可得到全新实例。

- 启动器绑定本地 Docker socket。要求 cgroup v2、systemd 委派、独立 BinderFS 的三个初始设备、4 KiB 页面、无 SELinux、可读取同版内核 VMAP_STACK 配置，以及两个相邻且分属不同物理核的逻辑 CPU。两个容器共用同一对 CPU。Android 限 1.95 核、1008 MiB、504 个任务，BinderFS 工具副本限 0.05 核、16 MiB、8 个任务。合计限 2 核、1 GiB、512 个任务。数据 tmpfs 为 128 MiB。
- 保留[原分阶段环境](../diagnostic/nas/README.md#运行边界与回退)的 SYS_ADMIN、BLOCK_SUSPEND、容器级 AppArmor 例外及 nice 限额。根文件系统只读，采用默认 seccomp，启用 no-new-privileges。无宿主图形设备、ADB 端口、KVM、宿主日志设备和外部网络。该环境不适合不可信应用或多租户。
- 每次由同一镜像的工具副本保持 BinderFS。Android 只得到本次三个设备。应用、框架和 APEX 的只读卷通过 Docker 从镜像填充。宿主核对私有挂载、资源、子组和压力文件的身份后，写入本次只读挂载的启动参数。命名空间链接、设备号与 inode 查询须成功且返回有效值，读取失败时不交付启动参数。脚本无需 AOSP 源码或外部 Android 二进制。
- 首次唤醒后，若窗口管理器再次熄屏，启动器仅在首次上滑请求前允许一次额外唤醒。系统 UID 两次检查用户 0 已解锁、设备未锁定、Launcher3 为前台应用、电源处于 Asleep 或 Dozing 且屏幕明确关闭。熄屏时焦点记录必须唯一，仅接受空窗口、通知栏或 Launcher3。重试和上滑共用同一轮确认流程，执行方核对双 Zygote、SystemServer、SystemUI、Launcher3 的 PID 和启动时刻。唤醒回执不会触发上滑，进入桌面后也不再自动输入。
- PID 1 通过 [desktop.rc](desktop.rc) 和 [boot.sh](boot.sh) 启动各服务。启动器不写入开机完成或退出动画标志。[welcome.sh](welcome.sh) 仅在新实例的用户 0 解锁、Launcher3 为前台应用、屏幕亮起、系统报告设备未锁定且通知栏占据焦点时请求上滑。启动期间最多三次，每次都等待上一次回执，给界面两秒响应并重新核对条件。首次唤醒前先核对五个原进程。执行方收到请求后先核对原进程，再由系统用户复查前台和窗口，收到有效回执后再次核对原进程。复核结束时，距请求超过 2 秒或距确认超过 250 毫秒就跳过。采样与输入之间仍有短暂间隔。确认进入桌面后不再注入输入。临时用户的屏幕超时设为 30 分钟，未改凭据策略。
- 本分支的空白离线实例在启动双 Zygote 前将普通广播队列上限设为 1，额外紧急队列设为 0，并读回两项设置。紧急广播仍可使用普通队列。并发减少可能增加派发延迟。下方 PR #9 归档镜像沿用原有并发设置。
- 本分支的 [Zygote 启动程序](zygote_pages.c)只接受两套既定服务参数。在原进程内禁用透明大页并读回，再执行对应的 app_process。启动时要求双 Zygote 和 SystemServer 的 `THP_enabled` 均为 0。这项进程级策略不改变宿主设置，可能增加页表和地址转换开销。PR #9 归档镜像需用当时的启动器复现历史结果。
- 在同一阶段设置并读回 `dalvik.vm.foreground-heap-growth-multiplier=0.1`。r2 ART 将前台增长系数由 3.0 调为 1.1，减少 GC 后允许的增长余量，可能增加 GC 频率。
- 本候选在双 Zygote 前启动[缓存回收程序](boot_cache.c)，占用主组一个任务，确认 home 后等待程序退出。程序在自己的挂载命名空间内核验宿主提供的私有组设备号、inode 和原 1008 MiB 上限，打开本组的 [memory.reclaim](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory) 后立即卸下临时挂载。原 cgroup 根保持只读。依赖内核对该接口的命名空间委派和 swappiness 参数支持。
- 启动期每次检查后等 100 毫秒。主组用量达到 864 MiB 时请求回收 48 MiB，指定 swappiness=0，至多 24 次。逐次记录用量与部分回收返回值。并发分配和内核回收都会影响前后差。该策略可能增加读盘和启动耗时，未改变硬上限或验收计数。
- 首次记录 SystemUI 和 Launcher3 身份前，先从原 SystemServer 的 events 日志确认用户 0 的唯一启动及对应绑定。两次进程名查询的 PID 均须与事件一致，两次读取的启动时刻也须一致。每个应用从开始等待绑定起单独计时 90 秒。首次命中进程名的查询必须在第 90 秒前返回。未命中时，只有返回码为 1 且输出为空才允许重试。到期后不再重试。确认 PID 和启动时刻的第二次采样沿用原判据。缺失绑定、PID 被替换或重复启动都不能发布有效身份。
- 空白实例在 `sys.boot_completed` 前停用 12 个包。停包结束时开机完成属性须仍为空。开机完成至少 15 秒后，依次恢复 documentsui、managedprovisioning、providers.calendar、settings 和 providers.contacts。待动画停止、系统用户确认 Launcher3 在前台（`cm17.desktop.focus=launcher`）且五个原进程身份一致，再依次启用 providers.media.module 和 photopicker。末包通过余量检查后再核对原进程，随后设置屏幕超时并唤醒。此时仍需等到 `cm17.desktop.focus=home` 才能确认进入桌面。
- 启停命令须成功，并按用户 0 的清单精确回读包名。启用前再次确认该包仍停用。另 5 个包 inputmethod.latin、cellbroadcastreceiver、nfc、android.ext.services、keychain 在本实例保持停用。该配置不覆盖输入法、NFC、正式控制台交互或完整应用集。
- 首批恢复限时 60 秒。两批的每次余量等待均限时 30 秒。每包前及每批末包后连续两次读取主 cgroup，间隔 1 秒，要求任务限额事件为零并至少剩余 32 个名额。联系人提供者启动前预留 50 个，依据是 I11r/s 触限时均观察到 acore 新增 18 个线程。启用前还会复查时限和余量。采样只能降低并发风险。整轮还要核对主辅 cgroup 的最终计数。
- `welcome.sh` 启动时按 `/proc/uptime` 计算 60 秒后的截止时刻，以百分之一秒为单位写入 `cm17.desktop.deadline`。等待 Launcher3、第二批恢复、设置屏幕超时、唤醒和确认桌面共用这 60 秒。首次唤醒后另保留 55 秒上限，以较早者为准。健康检查返回时已到期就丢弃结果。启动端在等待余量、启包前、输入前及接收 home 时复核时限，截止时间缺失、无效或剩余超过 60 秒时中止。正在执行的命令可能在截止时间后才返回。
- `boot.sh` 的 `ro.cm17.no_jit_profile=1`、`dalvik.vm.perfetto_hprof=false` 与 `debug.angle.feature_overrides_disabled` 中新增项由私有构建的 ART/ANGLE 变换读取，仓库不含这些二进制的构建输入；`libbinder` 的默认池 1 与显式上限 4 同样是私有构建，由台账记录摘要。按本仓库源码只能复现服务查询策略和启动脚本，不能从零重建 I11o 镜像。
- [health.sh](health.sh) 同时核对用户 0 已解锁、设备未锁定、唤醒状态、屏幕状态、前台应用与窗口焦点。[启动证据检查](evidence.py) 对照 init、Zygote 与 ActivityManager 的唯一启动记录。Docker 后续通过 [live.sh](live.sh) 核对五个原进程的 PID 和启动时刻、资源事件、开机与动画。正常休眠和切换应用不会触发自动输入。网络服务就绪、签名验证、文字输入和应用兼容性不在这项检查内。

## 冷启动验收与恢复

```bash
bash "$desktop/run.sh" "$image" --check
```

检查模式在自动进入桌面后继续观察 150 秒，两次截屏，核对 Docker 健康状态后回收。两次均检查 720×1280 原始帧的格式、长度、中央区域不透明且存在颜色变化，原样无损封装为 PNG。中央区域去掉上下各 100 行，至少一个色彩通道含 16 种不同值，至少一个通道中有 1% 以上的像素达到 48/255。该检查能排除黑屏，桌面身份由窗口和进程判据确定。日志、属性和截图仅留在当前私有工作目录，不能提交到 Git。复核 [实验记录](../../../docs/container17/progress.md#nas-离线集成镜像) 和 [已知限制](../../../docs/container17/blockers.md)。

本分支的 `--check` 在两次截图前检查 activity、network_management、netstats、connectivity 均归原 SystemServer，netd 与 dnsresolver 同属一个存活的离线进程，且两次身份一致。末次桌面检查保留实际用于身份核对的日志 `desktop.log`，再采集 `process.events`。要求 `boot.log` 和 `desktop.log` 中原 SystemServer 记录的 ActivityManager 启动集合完全相同，按 PID 和进程名逐一匹配用户 0 的启动与绑定事件。两个快照间新增或丢失启动也会失败，两份日志均保留供复核。检查覆盖实际启动的进程，不主动启动其他应用。

本分支的 `--check` 要求主辅两组最终 `pids.events` 的 `max`、`memory.events` 的 `max`、`oom`、`oom_kill` 均唯一且为零。主组在失败诊断前另存 `before-diagnostics.events`，便于区分诊断带来的资源消耗。主辅组分别在确认归属后读取最终计数，主组还须先通过末次存活与健康查询。读完即调用 Docker 删除该容器。验收截止到各计数文件的末次读取，读取与删除无法原子完成。即使没有发生 OOM，内存触限也会导致验收失败。下方 PR #9 配套启动器仍须手动核对内存 `max`。

检查模式在主动回收前再次核验 Docker 中 Android 的运行状态、进程、健康结果、辅助容器及私有 cgroup，回收完成后才输出通过。检查模式等待桌面时，在宿主侧定期采样主实例的任务、内存峰值及限额和 OOM 计数。如果主 cgroup 提前消失，启动器会报告该组最近一次完整采样，并注明缺少最终读数。缺少证据时检查失败并继续有序回收。普通模式保留容器的非零退出码，回收失败另行报告。若宿主中断或删除状态不明，启动器会尽量保留依赖及工作目录，按输出的完整 `run=` 值筛选 `cloudmobile.run` 标签，核对容器、挂载和卷的归属。先回收本轮 Android 副本，确认容器和私有 cgroup 已消失后再回收持有 BinderFS 的工具副本，最后清理本次临时卷及管道，核对读取进程已退出。保留旧镜像。回退时使用旧版镜像和配套脚本重新建立测试实例。

## 复建镜像

构建基于可信私有输入。Git 不含 Android 二进制、测试数据或原始日志。使用 Python 3.11 及以上版本，封装阶段还需 支持 Linux x86_64 和挂载命名空间的静态 C 编译环境（默认 `cc`，可用 `CC` 指定可执行文件）和 GNU tar、sed。[安装脚本](install_zygote.sh)核对两份原始 Zygote 服务摘要，只在原命令前插入进程级设置程序。原始构建从包含以下三个固定文件的目录构建，输出放在新的私有工作目录。

1. `base.tar` 来自未启动的 r2 原始四分区镜像的 Docker 导出。
2. `inputs.tar` 是 J52a 暂存结果中按 [文件映射](paths.txt) 选取的目录和文件，外加旧服务包。合成时跳过旧服务包，整体替换原 init 服务目录，保留全局 libselinux 与 libbinder。私有 Binder 库只用于隔离的 keystore2。
3. `services.jar` 保留 [Handler 修复](../diagnostic/nas_alarm.py) 和早期 DropBox 处理，去掉闹钟、锁屏读取探针并复原 r2 LockSettingsService。归档与同版对照仅 classes.dex 不同。

```bash
python3 -B "$desktop/assemble.py" "$inputs" runtime.tar
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
runtime=$(docker import --platform linux/amd64 --change 'ENTRYPOINT ["/init"]' \
    --change 'CMD ["second_stage"]' --change 'ENV PATH=/system/bin' runtime.tar)
image=$(bash "$desktop/build.sh" "$runtime")
```

[合成工具](assemble.py) 锁定三份输入的完整摘要。[构建脚本](build.sh) 核验运行层并只在从未启动的副本安装入口、缓存回收程序、双 Zygote 启动程序和健康检查。新镜像使用独立 ID。修改任一输入后需重新核验来源、导出、进程身份和冷启动。

## 从私有镜像仓库恢复桌面

以 PR #9 验收的 I12r 镜像为例。完整镜像和启动器分别保存在同一私有仓库。标签中的 `d56771ed3b61` 是 Docker 镜像 ID 的前 12 位。恢复时使用下表的完整清单摘要锁定两个版本。镜像用 Docker 拉取，启动器是包含一个压缩包的 OCI 制品，用 `regctl artifact get` 下载。

| 内容 | 标签 | 清单摘要 |
|---|---|---|
| Android 17 离线桌面，linux/amd64，37 层 | `android17-desktop-d56771ed3b61` | `sha256:f631ad7a1fd596c624834f53c99d30337ee5f7e937c33b2cb8d15d3bc83d15cb` |
| 配套启动器 | `android17-desktop-d56771ed3b61-launcher` | `sha256:dab4218ebf8865c5ade3f0d29dd26c57e708bf50daec5ee7b0a9f0796ea77e55` |

在符合[启动条件](#启动)的原 NAS 上，以 UID 1000 使用 Bash。先为 Docker 和 regctl 配置私有仓库读取权限，将 `CM17_REPOSITORY` 设为含主机名和仓库路径、不带标签的仓库名。下载阶段需要宿主机能访问仓库，Android 实例仍保持断网。

```bash
set -euo pipefail
umask 077
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
repo=${CM17_REPOSITORY:?请指定私有镜像仓库}
image_ref="$repo@sha256:f631ad7a1fd596c624834f53c99d30337ee5f7e937c33b2cb8d15d3bc83d15cb"
launcher_ref="$repo@sha256:dab4218ebf8865c5ade3f0d29dd26c57e708bf50daec5ee7b0a9f0796ea77e55"
image_id=sha256:d56771ed3b616daee5af26dbec7bcda8f0ba93a5d3c3e2486156ade1abcc92db
work=$(mktemp -d "$PWD/android17-desktop.XXXXXXXX")
cd "$work"
docker pull "$image_ref"
test "$(docker image inspect -f '{{.Id}}' "$image_ref")" = "$image_id"
regctl artifact get "$launcher_ref" > android17-desktop-launcher.tar.gz
echo '806dd315431e4d3b788d98139ae9209dc9188cdf452a8f5867b4b5bbf84d3cfb  android17-desktop-launcher.tar.gz' | sha256sum -c -
tar -xzf android17-desktop-launcher.tar.gz
sha256sum -c launcher.sha256
test "$(cat image.id)" = "$image_id"
```

校验通过后，在该目录运行 `./start.sh` 进入桌面，或用 `./start.sh --check` 做[冷启动验收](#冷启动验收与恢复)。启动器只使用本机的指定镜像，缺少镜像时会尝试加载同目录的[私有离线包](#私有离线包)。从仓库恢复时请先拉取镜像，压缩包中的 `image.sha256` 只校验离线归档 `android17-desktop.tar.gz`。回退时在新目录取回同一旧版本的镜像与启动器，保留原有目录。

启动器取自合并提交 `ca051309fd6cc9bc51b157b1ea1a95b2ab294f4c`，其中 `run.sh` 的 SHA-256 为 `3f8d94ff772a6b3ee03ce21296bd0c801f6c858c29a2b52e022aba200ed45a31`。仓库回读和脚本校验只确认交付内容。原 NAS 的冷启动结果及资源限制见 [PR #9 独立复核](https://github.com/dx2331lxz/cloudmobile/pull/9)。

## 私有离线包

在同一 NAS 上，`bash "$desktop/bundle.sh" "$image" "$output"` 将已验证的镜像 ID 导出到新目录。目录中包含 `android17-desktop.tar.gz`、镜像 ID、两份校验表、启动器和属性检查工具。整个目录须保存在可信私有存储中，校验表用于检测意外变动，不能证明外来包可信。

在该目录下运行 `./start.sh`。如果本机不存在指定的镜像，启动器会在校验归档后加载它。可用 `./start.sh --check` 执行一次完整检查并回收。只保留镜像压缩包时还需要上述实例启动器。未验证其他主机。
