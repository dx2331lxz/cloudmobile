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
- PID 1 通过 [desktop.rc](desktop.rc) 和 [boot.sh](boot.sh) 启动各服务。启动器不写入开机完成或退出动画标志。[welcome.sh](welcome.sh) 仅在新实例的用户 0 解锁、Launcher3 为前台应用、屏幕亮起、系统报告设备未锁定且通知栏占据焦点时请求上滑。启动期间最多三次，每次都等待上一次回执，给界面两秒响应并重新核对条件。执行方收到请求后先核对原进程，再由系统用户复查前台和窗口，超过 2 秒仍未确认或确认后超过 250 毫秒才收到结果时跳过。采样与输入之间仍有短暂间隔。确认进入桌面后不再注入输入。临时用户的屏幕超时设为 30 分钟，未改凭据策略。
- `boot.sh` 在 `sys.boot_completed` 之前用 `cmd package disable-user --user 0` 停用 12 个包，其中 7 个（documentsui、managedprovisioning、providers.calendar、providers.contacts、providers.media.module、settings、photopicker）在开机完成 15 秒后恢复，其余 5 个（inputmethod.latin、cellbroadcastreceiver、nfc、android.ext.services、keychain）在本实例中保持停用。停用/启用均回读状态并打印 `cm17-desktop disabled/enabled package`。这是为一次性空白实例压低启动峰值的固定行为，因此该镜像启动后没有输入法、NFC 等；正式控制台交互和完整应用集验证不适用。
- `boot.sh` 的 `ro.cm17.no_jit_profile=1`、`dalvik.vm.perfetto_hprof=false` 与 `debug.angle.feature_overrides_disabled` 中新增项由私有构建的 ART/ANGLE 变换读取，仓库不含这些二进制的构建输入；`libbinder` 的默认池 1 与显式上限 4 同样是私有构建，由台账记录摘要。按本仓库源码只能复现服务查询策略和启动脚本，不能从零重建 I11o 镜像。
- [health.sh](health.sh) 同时核对用户 0 已解锁、设备未锁定、唤醒状态、屏幕状态、前台应用与窗口焦点。[启动证据检查](evidence.py) 对照 init、Zygote 与 ActivityManager 的唯一启动记录。Docker 后续通过 [live.sh](live.sh) 核对五个原进程的 PID 和启动时刻、资源事件、开机与动画。正常休眠和切换应用不会触发自动输入。网络服务就绪、签名验证、文字输入和应用兼容性不在这项检查内。

## 冷启动验收与恢复

```bash
bash "$desktop/run.sh" "$image" --check
```

检查模式在自动进入桌面后继续观察 150 秒，两次截屏，核对 Docker 健康状态后回收。两次均检查 720×1280 原始帧的格式、长度、中央区域不透明且存在颜色变化，原样无损封装为 PNG。中央区域去掉上下各 100 行，至少一个色彩通道含 16 种不同值，至少一个通道中有 1% 以上的像素达到 48/255。该检查能排除黑屏，桌面身份由窗口和进程判据确定。日志、属性和截图仅留在当前私有工作目录，不能提交到 Git。复核 [实验记录](../../../docs/container17/progress.md#nas-离线集成镜像) 和 [已知限制](../../../docs/container17/blockers.md)。

检查模式在主动回收前再次核验 Docker 中 Android 的运行状态、进程、健康结果、辅助容器及私有 cgroup，回收完成后才输出通过。检查模式等待桌面时，在宿主侧定期采样主实例的任务、内存峰值及限额和 OOM 计数。如果主 cgroup 提前消失，启动器会报告该组最近一次完整采样，并注明缺少最终读数。缺少证据时检查失败并继续有序回收。普通模式保留容器的非零退出码，回收失败另行报告。若宿主中断或删除状态不明，启动器会尽量保留依赖及工作目录，按输出的完整 `run=` 值筛选 `cloudmobile.run` 标签，核对容器、挂载和卷的归属。先回收本轮 Android 副本，确认容器和私有 cgroup 已消失后再回收持有 BinderFS 的工具副本，最后清理本次临时卷及管道，核对读取进程已退出。保留旧镜像。回退时使用旧版镜像和配套脚本重新建立测试实例。

## 复建镜像

构建基于可信私有输入。Git 不含 Android 二进制、测试数据或原始日志。使用 Python 3.11 及以上版本，从包含以下三个固定文件的目录构建，输出放在新的私有工作目录。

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

[合成工具](assemble.py) 锁定三份输入的完整摘要。[构建脚本](build.sh) 核验运行层并只向从未启动的副本复制入口和健康检查。新镜像使用独立 ID。修改任一输入后需重新核验来源、导出、进程身份和冷启动。

## 私有离线包

在同一 NAS 上，`bash "$desktop/bundle.sh" "$image" "$output"` 将已验证的镜像 ID 导出到新目录。目录中包含 `android17-desktop.tar.gz`、镜像 ID、两份校验表、启动器和属性检查工具。整个目录须保存在可信私有存储中，校验表用于检测意外变动，不能证明外来包可信。

在该目录下运行 `./start.sh`。如果本机不存在指定的镜像，启动器会在校验归档后加载它。可用 `./start.sh --check` 执行一次完整检查并回收。只保留镜像压缩包时还需要上述实例启动器。未验证其他主机。
