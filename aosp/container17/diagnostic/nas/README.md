# Android 17 r2 在 NAS Docker 中的离线联合测试

[实验台账](../../../../docs/container17/progress.md) · [验收条件](../../../../docs/container17/milestones.md) · [历史基线](../../README.md)

**2026-12-16 · NAS 分阶段副本已进入真实桌面。** [J46a](#j46a-亮屏与桌面) 首次通过原系统进程两类闹钟实收、SystemUI 和 Launcher3 存活、前台焦点和桌面复拍。其他进程仍有启动错误。后续[集成版冷启动](../../desktop/README.md)已通过桌面验证，正式控制台交互待验收。下列记录仅覆盖 x86_64 userdebug 的[分阶段实验](../../../../docs/container17/progress.md#nas-断网闹钟与应用联测)。

## 结果与可核验依据

| 项目 | 实测及限制 |
|---|---|
| DNS | 原版 r2 解析器替换 [DNS 助手](offline_helper.cpp)后，导出符号 6 个、动态依赖 12 个，与原版一致。UID 0、1017、2000、10000 无句柄，1000 返回 v18。代理拒绝 getaddrinfo，8 秒后两项服务仍属于 PID 107。没有真实联网。另一台主机的[代理构造实验](../../README.md#离线-dns-专用库对照)采用不同实现，不能用本次结果证明其开表错误处理 |
| 网络 | J16c 的原生栈显示局域网访问事件环形缓冲区缺失。仅给断网副本设置空监听器。J17c 的 network_management、netstats 和 connectivity 均属于原 SystemServer 2352。J19a 的 ConnectivityService 初始化耗时 70 ms。局域网访问记录与隐私提示未覆盖 |
| ART | J16b 有 178 次定位错误。J16c 将应用及框架目录以八个独立只读卷提供，核对原文件和链接数。J17c 在同一配置下再次通过[严格检查](../artd.py)，114 个包对应 115 条结果，90 条跳过、25 条执行，定位错误 0。PID 峰值 331，未触发上限。内存峰值达 1 GiB，无 OOM kill |
| 显示 | 无 VKMS 和宿主 DRM 设备。minigbm、ANGLE、SwiftShader、Ranchu 与原版 SurfaceFlinger 联合运行。J17c 的原版 bootanimation PID 950 持续运行，三次 720 × 1280 采样各有 16,791 个非黑像素，三份原始缓冲区 SHA-256 均不同，目视确认标志。idmap2d 可启动和停止 |
| 音频 | J18d 的 audioserver 初始化耗时 592.631 ms。J19a 在同样配置下耗时 195.515 ms，PID 2580 注册 media.audio_flinger 和 media.audio_policy。原 SystemServer 2106 完成 AudioService，耗时 16 ms。样本不足以判断性能，未测试实际播放和录音 |
| 系统服务 | J18d 缺少配套设备内部服务。J19a 只读补入同版功能声明，配套设备和虚拟设备管理各耗时 2 ms。其后 BiometricService 构造报 `Gatekeeper service not available`。原 SystemServer 退出，Zygote 的重启钩子拉起新的 audioserver。测试返回 1。未覆盖设备配对或生物识别 |

## 准备测试副本

使用[同版本源码](../../../README.md)和可信的 r2 构建缓存。以下命令从 AOSP 根目录执行。`diag` 指向本仓库的 `aosp/container17/diagnostic` 绝对路径，`parent` 是私有临时输出父目录。第一条仅准备源文件。后续命令依赖原始 Ninja 图、响应文件和产物，生成单独的管理器、服务 JAR 和私有运行库。它们不会启动 Docker。

```bash
python3 -B "$diag/nas_inputs.py" "$PWD" "$parent" --private-psi --phone-heap
python3 -B "$diag/rebuild.py" "$parent" --platform-services --power-install \
  --composer --minigbm --health --power-hal --supervision --artd --joint-netd --nas-offline --gatekeeper --boot-apps
python3 -B "$diag/build_offline_maps.py" "$parent" --nas-offline --offline-alert --empty-profiles \
  --permission-notices --offline-loopback --empty-transport --offline-uid-stats
python3 -B "$diag/build_zygote_runtime.py" "$parent" --nas-app-labels --nas-vmap-stack --nas-gpu-memory
python3 -B "$diag/build_binder_metadata.py" "$parent" --nas-device-refusal
```

- [输入生成器](../nas_inputs.py)校验七个 r2 文件和四个生成结果。将 [单平面后端](linear.inc)附到 dumb_driver.c，将[选择条件](init.inc)放入 cros_gralloc_driver.cc。仅在 pastel 且不存在 /dev/dri 时选择该后端。只重编这两个对象，重链 vendor x86_64 的 libminigbm_gralloc.so，核对原版导出符号和依赖。禁止受保护和多平面缓冲区。
- 从 libnetd_resolv.so 原版链接清单中只替换一次 libdns_helper.a，沿用 r2 的 CFI 和 LTO 编译条件。助手仅为隔离进程初始化，拒绝网络查询。此变体与 [build_offline_dns.py](../build_offline_dns.py) 的代理补丁互相独立。JAR 中的[监听器变更](../build_offline_maps.py)核对系统 UID、userdebug、容器标志、离线解析器、宿主 BPF 目录不可见和仅有回环接口。
- [Binder 规则](../service_policy.h)只在显式请求完整的 NAS 联合模式时加入。UID 1003 只查 SurfaceFlinger、SurfaceFlingerAIDL、默认 IAllocator 和 mapper/minigbm。UID 1000 可注册 idmap。UID 1041 仅能注册三个默认音频 HAL 和两个媒体服务，查询限定在这五个名字和指定系统依赖。用[策略测试](policy_test.cpp)核对跨 UID、近似名称、错序、跨 PID、重复注册和列举拒绝。netd 和 dnsresolver 仍需同一 root 进程依次注册。
- [软件音频入口](audio_pcm.cpp)复用同版 AOSP 的 ModuleStub。链接输入包括生成的 Module.cpp、同版 Configuration.cpp、Stream.cpp、SoundDose.cpp、Bluetooth.cpp 和 stub 目录的实现。只留主输入和主输出两条 PCM 路由，使用 14 组原版手机音量配置。按[声明](cm17-audio.xml)和[服务配置](cm17-audio.rc)先启动 cm17-audio，等待原 SystemServer 发布 activity 和 advanced_protection，再启动原版 audioserver。两者均为 UID 1041，不增加实时调度权限。
- J19a 复用已有的 CompanionDeviceManager 包和服务规则，将原版 android.software.companion_device_setup.xml 只读映射到 /system/etc/permissions。未增加配对设备或输入设备。

### J20 至 J22 的离线启动依赖

- **Gatekeeper**　镜像自带 gatekeeperd，精简测试目录未加载它的服务声明，镜像也未包含软件 HAL。只读挂入同版软件实现与两份 VINTF 片段，保持主清单不变。按[服务声明](cm17-gatekeeper.rc)使用系统 UID 和空白的 `/data/misc/gatekeeper`（0700）。在软件 KeyMint 同期启动 HAL，先发布共享密钥服务，再发布 IGatekeeper。核对 keystore2 的双参与方协商后启动 gatekeeperd，检查三项注册与归属。J20b 的原 SystemServer 取得 IGateKeeperService 并发布 lock_settings、biometric 和 auth。未录入凭据，未验证硬件安全性。
- **lmkd**　[作用域工具](../cgroup_scope.c)仅在 `CM17_NAS_PRIVATE_PSI` 模式下将新建的 system 子组 memory.pressure 绑定在实例内。容器内外核对设备号与 inode，排除全局文件和 cgroup 根文件。PSI2 使用 2000 ms 窗口、原版 UID 1069 和 DAC_OVERRIDE、KILL，测试声明只启动一次。[查询探针](../lmkd_query.c)在八秒间隔前后返回同一进程和零计数。mlockall 与实时调度未成功。仅监控该子树，未经内存压力验证。
- **APEX**　[构建器](../build_binder_aidl.py)在 `--apex-config` 下显式选择 `--nas-apex-sessions` 才编入两项额外调用。每次要求调用者是持有 activity 和 package 的同一系统进程，且 [会话目录](apex_sessions.h) 真实存在、无链接并为空。只返回空列表或记录开机通知。安装、更新与回滚仍拒绝。J21a 通过真实查询。
- **离线告警**　J21a 在 NetworkStatsService 注册全局带宽告警时因 netd 拒绝而退出。J22a 的 JAR 只在原调用抛出 UnsupportedOperationException 时复查断网条件并记录异常，保留提供方回调。未实现带宽监控。

### J23 之后的增量配置

- **AdbService**　r2 的 init.usb.rc 负责创建数据目录，测试配置没有导入该文件。目录不存在时 AdbDebuggingManager 返回空路径，存储对象要求非空。J23a 在私有 tmpfs 确认父目录且目标不存在后，以 UID 1000 和 0700 创建空的 `/data/misc/adb`。不导入 USB 脚本，不提供授权文件。将实例的 `persist.sys.usb.config` 从 userdebug 默认值改为 none，确认 adbd 没有启动。原 SystemServer 完成阶段 550。
- **网络通知**　J23a 的 NetworkManagementService 设置防火墙类型失败，SystemServer 记录了启动错误。随后用户网络列表调用因同一服务拒绝导致退出。J24a 只在没有网络配置时处理列表调用的 UnsupportedOperationException，保留非空列表的异常。其后 PermissionMonitor 的首项 UID 通知导致退出。新增选项按两个原调用点分别核实环境与记录拒绝，保留原权限计算、撤销和其他异常处理。未改变 netd 的事务权限与拒绝行为。

### J25 以后的系统应用启动

- **回环事件**　J25a 保留两项 UID 通知拒绝。回环事件监听原生代码依赖缺失的 ringbuf，导致进程中止。仅离线副本在复查隔离条件后省略这个消费者。防火墙类型设置仍失败。
- **应用隔离**　[64 位运行库](../build_zygote_runtime.py)仅在用户 0 的应用 UID、容器、指定 userdebug 产品、两个显式诊断属性、无 SELinux 且两处标签均缺失时省略重标记。保持原版私有挂载、UID 切换、能力和 seccomp 路径。双 Zygote 启动前在实例内执行[私有映射](app_mirrors.sh)，逐个核验数据和 JIT 目录的设备号与 inode。
- **服务查询**　启用 `--boot-apps` 后，按 [r2 系统包与服务清单](app_queries.h)核对实时 UID、单一包名、系统来源、私有数据目录属主。包管理器未完成写入时拒绝。应用查询单独审计，应用注册和列举保持拒绝。应用不能直接查询 netd、DNS 解析器、密钥服务或 Gatekeeper。
- **提供者与网络栈查询**　仅在上述隔离策略下，电话五包组（UID 1001）、下载四包组、联系人提供者五包组和联系人单包可以为提供者权限检查取已发布的 `permission_checker`。网络栈三包组（UID 1073）可以查询已发布的 `netd`、`dnsresolver` 和 `netstats`。共享 UID 按完整包组授权。查询句柄后仍需通过原服务的操作权限检查。缺成员、错误属主、审计写入失败、未发布或请求订阅均不适用。
- **媒体集合类型**　同版 r2 的应用启动缓存含 `permissionmgr`，独立 `com.android.providers.media.module` 还需自行获取 `permission_checker`。即使客户端是 UID 1000，ContentProvider 仍会检查 GET_ANY_PROVIDER_TYPE 以决定是否清除调用身份。该系统单包只允许直接查询已发布的 `activity` 和 `permission_checker`，不继承通用绑定的三个额外服务。按[对照记录](../../../../docs/container17/progress.md#2026-12-28--issue-8-媒体集合类型对照)核对同一提供者 PID 的两条审计、调用方包组及集合类型输出。只取集合类型，不查条目。命令捕获异常时也可能退出 0。
- **统计服务查询**　r2 的 `apex/statsd.rc` 将 statsd 放在 main 类，未声明按需启动的 `aidl/stats` 接口。仅在 `--boot-apps` 的容器 UID 策略生效时，[查询变换](../offline_dns.py)在权限检查后对未发布的 `stats` 保留空句柄，省去向 init 请求启动的线程。已发布的服务、`statsmanager`、`netstats`、其他按需启动及拒绝路径保持原行为。

### J26 至 J28 的分阶段验证

- J26a 通过阶段 600 计时。无移动接口时仍调用内核统计同步，系统进程中止。J27b 仅在网络栈权限检查通过、核对离线环境、原接口列表确为空后省略本次采样。未实现内核统计。
- 只在实例内启用 `CM17_NAS_PRIVATE_PSI` 和 `CM17_NAS_APP_GROUPS`，核验 apps 与 system 分离、各自的设备号和 inode 与实例内外一致，父组保留只读。J27b 双应用已越过进程组创建。
- J27a 在启动应用前中止。J27b 仅向已发布句柄的直接查询入口加入应用规则，保留通知订阅、列举和注册的原限制。原 SystemUI 在创建 KeyguardManager 时退出，匹配构建映射的工厂依赖 trust 与 notification。权限控制器需要 search。该轮审计早于实际应用请求，不能认定应用查询成功。
- J27b 的 TrustManagerService 给用户 0 发送空通知，原事务拒绝导致 Java 抛出 SecurityException。J28 的[私有库](../binder_metadata.h)须显式构建并在离线 keystore2 内启用 `CM17_NAS_DEVICE_REFUSAL=1`。以原进程身份、只写一次的 PID、父 PID 和启动时钟核对来源。[精确匹配](device_notice.h)无附加对象、无尾随内容的同步 null 通知后，返回同版 AIDL 权限拒绝码 6，不调用授权实现。其他请求保留原规则。原 init 等待 odsign.key.done 后按 r2 关闭密钥启动阶段。该步骤没有恢复签名能力。

- J28a 的原 SystemServer 收到拒绝码 6 后继续启动。SystemUI 取到 trust，权限控制器取到 search。两者随后因系统进程退出而中断。另有被捕获的 KeyguardSliceProvider 注入异常，匹配 APK 的映射第 964 行指向 PowerManager。同版 SystemServiceRegistry 创建它时还需要 thermalservice。原系统进程在创建用户 0 的首把锁屏保护密钥时未取得安全级别。

### 用户 0 首次初始化

- [私有库构建器](../build_binder_metadata.py)需要同时指定 `--nas-device-refusal --nas-first-user`。[维护副本](../build_maintenance.py)单独指定 `--nas-first-user`。两个选项默认关闭。原始源码、接口与已应用维护补丁的副本均需通过[输入核对](../nas_first_user.py)。
- 仅在断网临时容器给 keystore2 额外设置 `CM17_NAS_FIRST_USER=1`。保留离线清单、软件 KeyMint、只读挂载与模块校验。初始化数据库前核验同一 tmpfs 上的空目录及属主和权限。仅允许原 SystemServer 在开机阶段调用，核对 UID、PID、父 PID 和启动时钟。
- [服务内检查](first_user.rs)按同版锁屏流程限制命名空间 103、首个保护密钥、算法、用途和用户。仅在软件 KeyMint 明确报告不支持回滚保护时允许同名重试。只有真实导入成功才接受一次用户 0 的初始化，拒绝沿用已有密钥。后续使用匹配本次的条目和内部 ID，保留原版 KeyMint 校验。空通知继续返回权限拒绝。没有给应用开放密钥服务。
- [状态与反例](first_user_policy.rs)只使用测试元数据。可在仓库根目录单独运行 Rust 对照。使用临时目录测试空白和已有数据，默认 Python 套件不依赖 Rust 工具链。

```sh
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -f "$work/policy" "$work/blank/.existing"; rmdir "$work/blank" "$work"' EXIT
  printf '#[path = "%s"] mod policy;\n' "$PWD/aosp/container17/diagnostic/nas/first_user_policy.rs" |
    rustc --edition=2021 --test -Dwarnings -o "$work/policy" -
  (cd "$work" && ./policy)
)
```

### J29a 的结果与剩余阻塞

原 SystemServer 2580 和双 Zygote 2506、2380 在间隔 10,153 ms 的两次采样中保持原 PID。阶段 600 耗时 110 ms。严格 ART 复核覆盖 114 个包、115 条结果，90 条跳过、25 条执行、路径错误 0。内存峰值 1 GiB、任务峰值 463，未触发 OOM 或 PID 限额事件。

| 核验项 | 实测结果 |
|---|---|
| 用户 0 | 空通知仍返回拒绝码 6。软件 KeyMint 不支持回滚保护，原 Framework 同名重试后成功导入保护密钥。原 vold 61 收到用户保护请求，keystore2 64 完成初始化，LockSettingsService 确认成功。该轮未启用文件级加密，未验证再次解锁、应用密钥或硬件安全 |
| 原 SystemServer | `timerfd_create(8)` 返回 `EPERM` 后，AlarmManagerService 使用 Handler。r2 第 4652 行未像常规路径那样先区分监听器与 PendingIntent，进入第 4598 行时对空 PendingIntent 调用 `isActivity()`。原进程在用户初始化成功后 88 ms 退出 |
| SystemUI | 取得 `thermalservice` 和 `slice`，但两次查询 `lock_settings` 均被拒。KeyguardStateControllerImpl 在判断锁屏类型时因空对象退出。J29a 的应用查询清单未包含该服务 |
| 其他应用 | 首个 HOME 为 Provision，已取得 `activity`。权限控制器取得 `legacy_permission`。两者在原 SystemServer 退出后报告 `DeadSystemException`。NetworkStack、SE、电话进程分别以 UID 1073、1068、1001 查询 `activity` 被拒 |
| 退出状态 | `sys.boot_completed` 为空，`service.bootanim.exit=0`，开机动画仍在运行，未进入 Launcher。`odsign.verification.success=0`，签名验证失败 |

[五轮记录](../../../../docs/container17/progress.md#j26a-至-j29a-复盘)含 J27a 主动中断，应用启动验证当时因次数上限暂停。后续按[任务授权](../../../../docs/development/agent-workflow.md#docker-适配的任务授权)继续。[回收复核](../../../../docs/container17/progress.md#j29a-启动与回收复核)确认无遗留。该轮未进行完整冷启动。

**复现范围**　仓库包含诊断源码、生成器和主机回归。NAS 的缓存提取、部分增量链接命令和运行脚本依赖私有目录，未作为通用部署入口提交。未从干净工作区重新执行全部步骤。

### J30 闹钟与应用查询

J29a 的原始异常栈和查询记录已复核。r2 只允许提交监听器、PendingIntent 二者之一。内核定时器不可用时，原 Handler 取出到期闹钟后直接访问 PendingIntent，既不支持纯监听器，也没有在该批结束时重新调度。

[生成器](../nas_alarm.py)核对原始文件 SHA-256，在全新目录生成副本。仅在 `ALARM_EVENT` 持有原锁的范围内调用同版 `deliverAlarmsLocked`、`rescheduleKernelAlarmsLocked` 和 `updateNextAlarmClockLocked`。复用正常投递的取消、超时、唤醒锁和计数逻辑，不再重复减计数。Handler 仍无法唤醒休眠设备。未增加唤醒能力。

在锁定 r2 的源码根目录设置 `AOSP`，从本仓库根目录运行下列命令。`WORK` 指向本次独立临时目录。主机差分使用 JDK 17，实际编译使用 r2 自带 JDK 25。

```sh
diag=aosp/container17/diagnostic
alarm="$AOSP/frameworks/base/apex/jobscheduler/service/java/com/android/server/alarm/AlarmManagerService.java"
python3 "$diag/compare_nas_alarm.py" "$alarm"
python3 "$diag/nas_alarm.py" "$alarm" "$WORK/handler"
python3 "$diag/nas_alarm.py" --probe "$alarm" "$WORK/observed"
```

- [JVM 对照](../compare_nas_alarm.py)直接取两版 Handler 和 r2 的常规分发、参数选择及回调分支。测试替身核验到达顺序、已取消重复闹钟、失效监听器、计数和再次调度，不覆盖内核计时、真实超时和端到端唤醒锁。
- 默认副本不发测试闹钟。`--probe` 仅用于一次性空白实例，在首次备用分发执行完并释放锁后，[注册实例内接收端](NasAlarmProbe.java)，用真实 AlarmManager 分别在 1700 和 3600 ms 后投递一次监听器和广播。核对原 PID 的实际接收次数和时间，不将排队成功当作送达。
- [应用策略](app_queries.h)仅给实时包清单中 UID 唯一、数据目录核验通过的 SystemUI 新增已发布的 `lock_settings` 查询。注册、订阅、列举和其他包保持原规则。仅在探针构建用 [JDK 25 对照工具](ObserveBlankRead.java)读取同版 `combined/services.jar` 并写到新 class 文件。在原权限检查、实际取值后，复制返回值供空白用户判定，保留原返回指令。只记录成功读取的应用 PID、UID，不输出凭据或返回值。与系统进程、应用审计及启动时间交叉核验。
- 按 r2 原始 javac 和 JarJar 命令重编，原版 Handler 经转换必须与合并包同名 class 逐字节相同。仅替换该内部类。探针构建另加两个接收端类和上述观测类改动，逐条比对其余内容。原 R8 命令重放后 63 个归档条目内容均与安装包一致，整体仅差 ZIP 中 `classes.dex` 模式的一个字节（0644 和 0755）。仍按原摘要校验安装包和完整框架目录，计算单文件替换后的预期目录摘要，再核对私有卷和 Android 只读视图。

各轮结果和累计次数见[分阶段台账](../../../../docs/container17/progress.md#nas-断网闹钟与应用联测)。带探针 JAR 只用于分项验收，撤下临时卷即可回退。

### J31 之后的离线依赖

- J30b 原 SystemServer 受 16 MiB 的 Java 堆增长上限影响，在阶段 520 后分配失败。J31a 在双 Zygote 启动前确认六项属性均为空，按同版 `frameworks/native/build/phone-xhdpi-1024-dalvik-heap.mk` 配置 8 MiB 初始堆、96 MiB 增长上限、256 MiB 最大堆和原有三项 GC 参数。容器仍限 1 GiB。生成文件 `phone-heap.prop` 仅用于该规格的临时实例。
- J31a 原系统进程确认 SystemUI 成功读取空白用户的锁屏类型。随后 `bpfGetUidStats` 构造 `BpfMapRO` 时中止。r2 的 `BpfNetworkStats.cpp` 仅在表存在且找不到对应 UID 时返回零流量。表不可用属于读取错误，JNI 的错误结果为空，`TrafficStats.getEntryValueForType` 将其解释为 `UNSUPPORTED`。
- [统计副本](../build_offline_maps.py)的 `--offline-uid-stats` 必须与 `--nas-offline` 一起使用。保留 `getUidStats` 的调用者校验。仅在看不到 `/sys/fs/bpf/netd_shared` 且重新核对断网环境后记录不可用并返回空。保留有表时的原生路径、接口和总量统计。未挂载宿主 BPF 表。
- J31a 中 Settings 的 FallbackHome 因缺少安装器挂载源退出。新版[私有映射](app_mirrors.sh)仅在确认 `/mnt` 是独立 tmpfs 且目标不存在时创建空白的 `/mnt/installer/0`，交给原版 Zygote 绑定。没有实际的 FUSE 和 OBB 数据。SystemUI 还会等待原生 `sensorservice`，沿用与锁屏查询相同的包身份核验。
- J32a 的 `AppProfiler.reportMemUsage` 经 `MemInfoReader` 调用 `Debug.isVmapStack`。内核未提供 `/proc/config.gz`，r2 的 `LoadKernelConfigs` 返回 `-ENOENT`，JNI 断言中止。该位决定内核栈是否已计入虚拟映射内存。仅在同一内核的 NAS 主机运行 `python3 -B "$diag/nas_vmap.py"`，从受保护的 `/boot/config-$(uname -r)` 读取唯一的 `CONFIG_VMAP_STACK` 值。核对容器内外内核版本一致、原属性为空、原配置路径缺失后，在双 Zygote 启动前只传入 `ro.cm17.vmap_stack` 并回读。禁止猜测，缺少可靠配置时停止该项。
- [运行库选项](../build_zygote_runtime.py)只在指定产品、userdebug、离线系统服务属性、容器标记与系统 UID 同时符合，且缺失返回码与空配置同时成立时使用该值。原配置可读时保持原算法，其他错误保留断言。未改动 libvintf 或挂入宿主文件。该轮还确认权限控制器的 SafetyCenterReceiver 依赖已发布的 `safety_center`，仅向该包增加同名查询。

### J33 之后的线程与应用依赖

- J33a 的 `MediaRouter.Static.rebindAsUser` 对空句柄调用 `registerClientAsUser`。J34a 原 SystemUI 已取得 `media_router`，Launcher3 也为 Quickstep 启动。R8 映射第 302 行指向 NetworkScoreManager。WifiStatusTrackerFactory 允许缺少 WifiManager，要求同时提供 NetworkScoreManager 和 ConnectivityManager。J36a 的 `network_score` 查询通过。复核 r2 ActivityManagerService 第 3642 行后确认 `connectivity` 在绑定应用时传入，已撤下 J35a 为它增加的直接查询。SystemUI 的 ZenModeControllerImpl 另需 `contextual_mode`，Launcher3 需要 `sensorservice`。始终保持容器断网。
- J33a 和 J34a 均有线程创建失败及 PID 限额事件。r2 SwiftShader 默认按在线处理器数量选择至多 16 个工作线程。J34a 起只读挂入 [SwiftShader.ini](SwiftShader.ini) 至容器根目录，限制工作线程数为 2。J35a 起在 Zygote 启动前确认 `dalvik.vm.extra-opts` 为空，设置 `-XX:ParallelGCThreads=1 -Dkotlinx.coroutines.scheduler.core.pool.size=2` 并回读。这些参数只对应 2 个 CPU 的临时副本。保留 512 个任务与 1 GiB 内存上限。
- J35a 内存统计中止点移至 libmeminfo 的 `ReadProcessGpuUsageKb`。r2 的 `android_os_Debug_getGpuTotalUsageKb` 对读取失败返回 -1。仅启用 `--nas-gpu-memory` 时，在上述离线系统进程条件、pastel 软件渲染和 GPU 内存表路径返回 ENOENT 同时成立时，直接保留 -1。表存在或权限不足仍走原生读取。未改动应用侧 GPU 或真实内存统计。

### J37 的处理器与就绪核验

J34a 至 J36a 的 SystemServer 初始化线程池均创建了 16 个线程。r2 的 `Runtime.availableProcessors()` 使用 `_SC_NPROCESSORS_CONF`，bionic 从 `/sys/devices/system/cpu/possible` 计算处理器数量。Docker 的 CPU 时间配额无法单独约束这个读数。

1. 在测试进程的调度范围内选择两个编号相邻且物理核心不同的在线 CPU。保留 `--cpus 2`，把这两个编号作为本次测试的 `--cpuset-cpus`。缺少合适核心时停止该项。
2. 在本次空白准备卷写入同一范围的单行文本。仅在测试实例中将该文件只读绑定到 CPU 目录中的 `possible`、`present` 和 `online`。不写宿主 sysfs，不改变其他实例。
3. 比对 Docker 实际参数、实例 cgroup 的 `cpu.max` 与 `cpuset.cpus.effective`、实例 PID 1 的 `Cpus_allowed_list`、三个挂载的只读属性及内容。再核对原 SystemServer 的线程池日志和宿主原有范围。此项不隔离宿主拓扑信息。
4. J37a 缺少 KeyMint 的早期补丁级别日志。J37b 在临时 init 脚本的 `start vendor.keymint-default` 前等待 `logd.ready=true`，成功取得同一 HAL 的日志并核对 40 个模块的原摘要。保留服务所有权、调用时序和补丁级别的原检查。

### J37b 开机属性与图形查询

J37b 两次开机采样间隔 9,202 ms，原 SystemServer 仍在，阶段 1000 返回，`sys.boot_completed=1`，`init.svc.bootanim=stopped`，`service.bootanim.exit=1`。两类回调分别在 1701、3606 ms 到达。原 SystemUI 读取空白锁屏类型后，ClipboardListener 因剪贴板服务查询被拒而退出。Launcher3 在 GraphicBufferMapper 初始化时中止。前台仍为 Settings 的 FallbackHome，用户 0 只观察到 RUNNING_LOCKED。ART 收到 94 条结果，严格检查失败。

- 仅向 SystemUI 提供已发布的 `clipboard` 查询。没有测试读取剪贴板内容。
- r2 的 Gralloc5 先查默认分配器声明，再请求句柄。libbinder 加载 mapper 前另查声明及 APEX 信息。[生成器](../offline_dns.py)仅在启用 NAS 启动应用诊断时，按 [包身份策略](app_queries.h)在 `isDeclared` 允许 SystemUI、Launcher3 查询 `android.hardware.graphics.allocator.IAllocator/default` 和 `mapper/minigbm`。在 `updatableViaApex` 仅允许两者查询同一 mapper。拒绝 accessor 别名，沿用真实 VINTF 结果，保持注册、订阅和列举的原有检查。
- r2 的 UserController 在开机阶段完成后检查用户的凭据加密存储状态。首次初始化、用户解锁、应用进程存活和前台窗口须分别取证。在无文件级加密的测试卷观察到解锁也不能证明真实加密卷可用。

### J38a 的闹钟状态读取

退出诊断调用 `dumpsys alarm` 时，Java 仍在查询下一个内核闹钟。r2 的 `android_server_alarm_AlarmManagerService_getNextAlarm` 直接调用 `impl->getTime`，无驱动时指针为空。J38a 原系统进程因此崩溃，随后观察到替换 PID。回查 J37b 同样命中，时间在开机采样之后，保留两路实收与开机属性记录，原进程全程稳定性未通过。

[生成器](../nas_alarm.py)现在还在两处内核状态读取之前检查驱动。无驱动时显示不可用，保留 Handler 状态与其他统计。JVM 对照直接提取两版打印分支，有驱动时的调用顺序和文本一致，无驱动时不发起读取。新增的外部类在 JarJar 后还需把唯一的 `android/app/Flags` 类引用重定位到 `com/android/internal/hidden_from_bootclasspath/android/app/Flags`。同版未改外部类和 Handler 均与合并包逐字节一致后才替换两个类。

J38a 原 SystemUI 与 Launcher3 均通过图形声明和 mapper APEX 查询。原 SystemUI 取得 `clipboard`，随后创建 ShutdownUi 失败。匹配 APK 的 R8 字典第 673 行指向 `provideNearbyManager`，与该进程最后一次 `nearby` 查询拒绝和系统进程发布记录一致。此项仅允许已核验的 SystemUI 查询已发布服务。容器仍断网。

### J39a 的开机后检查

1. 在独立运行目录用私有 FIFO 收集测试实例 `/dev/kmsg` 的写入，只有一个读取进程向记录文件追加。原有普通文件被多个写入者从不同偏移写入，J38a 的 DNS 启动行数从 1 变为 0，服务 PID 和启动时钟均未变。保留唯一启动行、服务归属和启动时间检查。回收容器后关闭管道并等待读取进程退出，不使用宿主内核日志。
2. 只在测试副本把 main、system 两个日志缓冲区从 256 KiB 增至 4 MiB 并回读。J38a 单独扩容后仍缺少 ART 记录。J39a 同时把测试 logd 的 nice 从 10 调到 -4，核对实际值后取得全部 115 条结果。没有单独证明哪项调整解决了采样丢失。
3. J39a 两次读取闹钟状态后原 SystemServer 仍在。监听器和广播各一次，1701、3602 ms。APEX 收到原系统进程的开机通知。原 SystemUI 已取得 nearby，匹配 R8 映射第 1068 行指向安全中心。只为该包补上与权限控制器相同的 `safety_center` 查询。
4. r2 的 ActivityManagerService 在 `finishBooting` 中先发布 `sys.boot_completed` 与 `dev.bootcomplete`，再调用 UserController。J39a 的初始策略要求前者始终为空，导致首次解锁被拒。修订后要求首次创建时两者都未设置，首次解锁时两者都精确为 1。保留原 SystemServer 身份、不可复用的空白会话和真实操作结果校验，未设置任一完成属性。
5. J39a 的 lmkd 主进程收到 `--boot_completed` 请求后，在 `init_memevent_listener_monitoring` 等待没有启动的 BPF 加载器，临时客户端也滞留。只在确认未挂载 BPF 表、未启用加载器的离线测试中，给 [nas_inputs.py](../nas_inputs.py) 的 `--private-psi` 加上 `--psi-only`，只省去此项 BPF 内存事件请求。保留原版二进制、私有 PSI、重新配置触发器和查询回应检查。默认副本保留所有触发器。

### J40a 之后的用户目录准备

J40a 首次初始化和后续密钥操作返回成功，用户状态仍为 RUNNING_LOCKED。vold 在 `IVold.prepareUserStorage` 中为 `/data/system_ce/0` 设置文件创建上下文时返回 EINVAL，UserDataPreparer 重试后进入恢复分支。副本没有启用恢复服务，原 SystemServer 因此退出。不要启用恢复写入，测试只使用一次性空白 tmpfs。

[目录适配生成器](../nas_vold.py)校验同版的 `system/vold/Utils.cpp`、`vold_prepare_subdirs.cpp` 和 P11 清单，生成独立目录。只改两处设置目录标签的分支。为原生的 `fs_prepare_dir`、用户 0 的目录权限、媒体 ACL、策略和返回值保留原代码。未改设备节点、其他用户、可移动存储、恢复服务或宿主安全策略。

```sh
python3 -B "$diag/nas_vold.py" "$AOSP" "$WORK/manifests.txt" "$WORK/ce"
```

- 用锁定的同版编译参数重编 libvold 的 Utils 对象，替换静态库副本中唯一的同名对象，再重链 vold。子目录工具仅重编 `vold_prepare_subdirs.cpp`。核对原始与新程序的动态导出和依赖，再把两个程序只读挂入本轮副本。生成器不负责恢复私有编译缓存。
- 在 Zygote 启动前核实空白数据卷、用户 0 绑定、原始属性、内核文件系统列表和未启用文件加密。按 r2 init.rc 在测试卷提供 `/data/vendor_ce`，属主与组为 root，模式 0551。只有本轮临时实例启用 `ro.cm17.blank_ce=1`。
- 两个程序均要求 root、指定的 userdebug 产品、诊断开关与容器标记、两个自然开机属性、无加密的内存卷和未启用 SELinux 的内核。只对 r2 首次准备的用户 0 目录和本版清单内的模块目录应用。任何一项不符都沿用原始标签分支。无 SELinux 的测试不能验证启用 SELinux 的目标。

J41a 在 `/data/system_ce/0` 通过后，创建 `/data/vendor_ce/0.new` 失败。r2 的 `FsCrypt.cpp` 第 398–434 行先在临时名称下准备不存在的目录，再原子重命名。J41b 只为本次布局中原本缺少的两个目录补充 `/data/vendor_ce/0.new` 和 `/data/media/0.new`。核验时应检查两个临时名称都已消失，最终属主、组、访问模式和用户 0 的数据映射正确。不要按后缀匹配其他目录。

J41b 收到 USER_UNLOCKED 广播，Settings 的 FallbackHome 找到 Launcher3。QuickstepLauncher 的 CustomWidgetManager 第 182 行调用了空对象的 `getInstalledProvidersForProfile`。SystemUI 和 Launcher3 查询 appwidget 均未得到句柄。r2 的 SystemServer 第 2642–2645 行要求声明 `FEATURE_APP_WIDGETS` 或启用资源 `config_enableAppWidgetService` 才会启动服务。已有平台注册和按包查询规则涵盖 appwidget，需分别验证功能声明、服务发布及实际使用。

### J42 桌面小部件与服务查询

r2 的 `frameworks/base/core/res/res/values/config.xml` 第 5018 行默认关闭 `config_enableAppWidgetService`。未直接测量运行时资源覆盖。原镜像副本的系统权限目录没有 `android.software.app_widgets.xml`。在 [nas_inputs.py](../nas_inputs.py) 显式使用 `--app-widgets` 可以同时提取同版声明，未传选项时沿用原输入集合。只读映射到 `/system/etc/permissions/` 下的同名文件，校验来源、副本和运行环境三处摘要，保留其余权限文件。

J42a 的 SystemServer 启动 AppWidgetService，两个包的原进程均取得句柄。状态转换和 `dumpsys user` 确认用户 0 为 RUNNING_UNLOCKED。QuickstepLauncher 仅出现在 `mFocusedApp`，实际窗口焦点仍为空。该轮未通过使用中桌面的验收。

- Launcher3 的 `SearchRoleApi.kt` 第 96 行通过 RoleManager 判断角色是否可用，两个失败进程的 `role` 查询均被拒。
- SystemUI 已取得安全中心，NotificationMemoryMonitor 注册回调时缺少 `statsmanager`。同版 StatsCompanion 在启动时发布该服务。
- [查询规则](app_queries.h)只向对应包补充上述精确查询。保留访问服务本身需要的真实权限。应分开核对服务 PID、原应用 PID 和启动时刻、解锁后的焦点窗口、可见状态与两次采样之间的存活情况。

### J43 至 J45 的用户解锁与启动峰值

- J42b 的 SearchRoleApi 在角色不可用时继续查询 SearchManager。J43a 给 Launcher3 补上 `search` 后，后续进程在 StringCache 的企业资源查询中缺 DevicePolicyManager。SystemUI 取得统计服务后，DataSaverControllerImpl 的省流量监听缺 NetworkPolicyManager。J44a 分别验证了 Launcher3 的 `device_policy` 和 SystemUI 的 `netpolicy` 查询。r2 的 SystemServiceRegistry 第 621–631 行在非手表产品上用真实服务构造 VpnManager。J44a 原 SystemUI 因缺 IVpnManager 退出，J45 起只对该包增加已发布的 `vpn_management` 查询。没有建立 VPN、放开网络或调整服务端权限。
- 在一次性卷确认 DeviceConfig 原键均为空，且服务归属原系统进程。J44a 将 `activity_manager` 下的 `max_cached_processes` 设为 1，`no_kill_cached_processes_post_boot_completed_duration_millis` 设为 0。核对每次写入的回读和 `dumpsys activity settings`，由 ActivityManager 自行回收空进程。J44a 峰值 506 个任务，实际回收 Provision、Settings、KeyChain。J45a 在设置前达到 512 个任务。J45b 将设置移到首次优化期间，额外测试 `no_kill_cached_processes_until_boot_completed=false`。这些设置随测试卷销毁，正式资源参数未定。
- r2 的 `system/logging/liblog/logd_writer.cpp` 会把发送失败记录到事件缓冲区，标签 1006。原 SystemServer 在首次优化和网络服务启动附近的累计丢弃计数，J44a 为 422，J45a 为 219。后者在容器内使用 logd nice -12。无法据此恢复具体丢失内容。J45a 有 115 条结果，未执行完整顺序与错误校验。单独记录计数，缺一项仍按失败处理。

### 仅对已有的 Launcher3 数据目录检查标签

J44a 的 installd 在用户解锁时对 `/data/data/com.android.launcher3` 调用 lgetfilecon，返回 ENODATA。r2 的 AppDataHelper 第 245–254 行收到创建错误后先销毁应用数据再重建。已启动的 Launcher3 仍使用原有挂载，在打开 launcher.db 时报告缺少数据库目录。替换进程能更进一步。需要对照同一进程与解锁前后目录编号，不能只看进程名。

[临时生成器](../nas_installd.py)只供本任务空白卷使用。以锁定源码生成独立副本，按同版编译图只重编 InstalldNativeService 对象，重链并对比动态导出和依赖，再只读挂入本次测试。原版所有权与缓存目录操作先执行。只有在已有目录且没有中断的恢复操作时，才检查首次读取的原错误码。条件包括原 SystemServer 的 Binder 身份和启动时刻、唯一系统包及 UID、真实目录和属主、两个开机属性、无文件加密的临时卷以及无 SELinux 的指定产品。仅对该精确目录的 ENODATA 省略标签更新。保留其余包、初次创建、其他错误和标签后读的原始处理。

可以用 `CM17_INSTALLD_R2_ROOT` 指定同版源码根，运行 `python3 -B -m unittest discover -s aosp -p test_nas_installd.py` 追加真实输入核验。跨模块复用方案见[讨论稿](../../../../docs/container17/selinux-options.md)。

### J46a 亮屏与桌面

J45b 的原 Launcher3 在用户解锁前后保留了同一目录，数据库属主正确。该轮的合成器探针返回 2。复核 [render_probe.cpp](../render_probe.cpp) 发现原入口要求完成属性为空，开机后还未发送事务就退出。另一次熄屏发生在无操作 10,002 ms 后，屏幕关闭时的黑色截图不能用于判断桌面渲染结果。

2026-12-16 14:58–15:02 的 J46a 为第 27 轮应用分阶段验证，脚本退出 0。以下检查包含并行的窗口观察和空白锁屏唤醒操作，单独运行分阶段脚本不能复现全部操作。

1. 保持 J45b 的临时缓存设置，在首次优化期间回读三个键。开机前继续运行原版 `composer` 模式。另将同版编译的探针放在独立路径，确认 `composer-after-boot` 在开机前拒绝。开机后确认旧模式拒绝，再以 UID、GID 1000 执行新模式。要求两个完成属性为 1、动画停止和退出、指定的空白断网测试环境，不接受 VKMS。两次核对原 SurfaceFlinger、两个服务的 ping 和真实接口描述，保留原有绘图阶段限制。
2. 原 SystemServer 3077 接收监听器及广播各一次，延迟 1728、3603 ms，间隔 9516 ms 再次核对相同结果。原 SystemUI 3861 读取空白用户锁屏类型成功。两次无驱动闹钟状态读取后原系统进程仍在。ART 114 包、115 条，90 跳过、25 执行。lmkd 1346 三次查询均返回 0。阶段 1000 返回，APEX 收到开机通知，动画自然停止。
3. 核对用户 0 从 RUNNING_LOCKED 经 RUNNING_UNLOCKING 到 RUNNING_UNLOCKED，实读 `dumpsys user`。Launcher3 解锁前后在实例初始挂载空间的目录设备号与 inode 相同，目录模式 0700，数据库已创建，属主均为该包 UID。未通过应用进程根目录直接读取其挂载编号。解锁前仍可观察到首次创建的恢复重试。
4. 在 15:00:54 和 15:01:04 两次获取双 Zygote、SystemServer、SystemUI 和 Launcher3 的 PID 与进程启动时刻，五个身份均一致。两个应用分别只有一次启动记录。核实本轮只读根、无网络、空白临时卷、未替换的系统进程、无凭据的锁屏读取、桌面启动及实际用户状态后，才在本实例通过 `cmd input keyevent KEYCODE_WAKEUP` 唤醒。确认屏幕已亮、焦点为 NotificationShade、目标是 Launcher3 后，用 `cmd input touchscreen swipe 360 1080 360 215 320` 上滑一次。未修改用户锁屏配置。
5. 对显示服务实际返回的显示 ID 采集 720×1280 图像。两次核对前台窗口、原应用身份与截图，相隔至少 9 秒。QuickstepLauncher 同时取得窗口焦点和前台 Activity，桌面包括壁纸、状态栏、图标和搜索框。锁屏显示存储空间不足。原始画面留在私有工作区。此项未覆盖已知图层像素、控制台输入、凭据解锁或持久化。

当轮任务峰值 487，内存峰值 1 GiB，任务上限、OOM、OOM kill 事件均为 0。liblog 报告丢弃 278 条，其他 17 个进程 PID 出现 attachApplication 空引用，网络管理服务就绪仍报错。按[阻塞记录](../../../../docs/container17/blockers.md)分别处理。分阶段通过不代表完整冷启动通过。

### J47 至 J49 输入法和图形

J46a 的 17 个异常 PID 属于 10 类进程。按同轮 `Start proc`、原系统进程和崩溃 PID 关联，Provision 已取得 activity。J47a 在 NAS 的 [activity 调用方审计](../service_policy.h)中增加 PID 后，电话、SE 和网络栈的 5 个进程各有两次拒绝。审计不会授予服务查询、注册或列举权限。

- 原版 ActivityThread 在绑定输入法前调用 ActivityManager。J47a 的 5 个 LatinIME 进程均已取得 activity，但各有两次 SurfaceFlingerAIDL 拒绝。r2 的 DisplayEventReceiver 第 38–71 行通过 ComposerServiceAIDL 创建事件连接。
- J48c 的 4 个 LatinIME 进程已取得上述两个句柄，随后各两次查询 SurfaceFlinger 和一次查询默认分配器声明被拒，均在加载 mapper 时中止。复用 [J37b 图形路径](#j37b-开机属性与图形查询)时，输入法只能查询这四个已发布的句柄。mapper 仅允许声明和 APEX 元数据查询。默认分配器只允许声明查询及真实的已发布句柄。保留实际 VINTF 结果，拒绝 accessor、近似服务名和共享 UID。
- [独立主机用例](../../../test_nas_ime.py)在每次查询时替换用户 0 的包清单与目录属主，核对身份变化、发布状态、元数据和其他包的拒绝情形。用户数据、键盘输入和实际窗口必须单独验收。

### J48c 已知图层

仅在空白断网的分阶段副本上，SurfaceFlinger 与原开机动画已经启动，双 Zygote 尚未启动时运行。使用同版 framework 类路径编译 [NasLayerProbe.java](NasLayerProbe.java)，用 r2 D8 生成只含 classes.dex 的只读 JAR。沿用容器 init.environ.rc 的运行时目录和 derive_classpath 实际导出的类路径。以 UID、GID 1000 执行 app_process64，使用前台工具模式。设置超时，关闭输入或退出后核对撤销。

1. 检查显示编号、原合成器与动画 PID 和启动时刻，读取动画图层列表。探针在原动画之上创建临时黑色背景，保持下方动画运转。
2. 按 `before`、`red`、`green`、`after` 四个握手点依次使用 UID 1000、GID 1003 取得原始 screencap。每次完整采样后向工具写入一个换行符。色块为左上角 (137, 241)、宽 64 高 32 的不透明图层。
3. 由 [nas_layer.verify](../nas_layer.py) 核对四份小端 RGBA_8888、sRGB、720×1280 数据。红绿两帧分别比较全部像素，移除色块后要求与首帧逐字节相同。撤掉背景后单独复查无残留图层、非黑画面及原进程身份。J48c 通过这组检查，同轮 ART 缺一条，保留退出 44。

### 系统服务发布前的错误上报

J46a 在约 743 ms 内记录了 2397 次 DropBox 未发布异常。r2 的 SystemServiceRegistry.onServiceNotFound 对系统 UID 调用 Log.wtf。ActivityManagerService 异步处理报告，先写事件和统计，随后在 addErrorToDropBox 中通过同一个注册器查找服务。这会在服务发布前排入下一条报告。

仅在单独生成诊断服务包时使用 [JDK 25 工具](GuardEarlyDropBox.java)。从同版合并包提取原 ActivityManagerService.class，以原文件和新输出路径为两个参数。工具校验摘要，只在 addErrorToDropBox 内对紧跟 DropBoxManager 类常量的那一次调用接入 [NasDropBox](NasDropBox.java)。显示和锁屏查询、原异常处理、空返回和上报逻辑均保留。

此逻辑只在指定产品、userdebug、离线和空白卷标记、系统 UID、未就绪且两个开机属性均为空时生效。检查启动记录内的 PID 与父 PID，启动时刻字段仅核对正整数格式。原进程的实际启动时刻仍由分阶段脚本独立复核。只对 system_server 的 WTF 预查服务，未发布时记录警告并返回空，防止错误上报产生同类错误。已发布及其他路径调用原 Context。主机[行为对照](../../../test_nas_dropbox.py)使用合成注册器。

应用崩溃报告的诊断候选须显式给 `GuardEarlyDropBox` 加 `--crash-report-fallback`。编译同版 `NasDropBox.java` 后，用 [CopyDropBoxCrashReport](CopyDropBoxCrashReport.java) 把新增方法写入固定摘要的已安装 helper，保留原构造和方法。两项工具都要求新输出文件。包装前核对原 class、基线变换和候选的字节码，并检查同步执行、限频和系统进程自身崩溃的等待保持原路径。

报告先走原线程创建。在空白离线实例开机前，只有外部进程的 `crash` 遇到同版 ART 和 Bionic 的 `pthread_create` EAGAIN 时，才把原报告任务转交给 AMS 已初始化的后台 Handler。调用者不等待报告写入。接受后尝试记录原异常，无法排队仍抛出原异常。任务上限事件和应用原始崩溃仍视为失败。主机测试覆盖排队、原异常及告警失败，真实报告写入和后台队列的后续进展须独立检查。

J49a 仍有 1035 条服务缺失异常。J50a 启用诊断包后保留 4 条原始告警，缺失异常为 0，启动后 DropBox 仍由原 SystemServer 持有。对照包按 r2 的 R8 和归档步骤重建，先核对 J39a 的参考 DEX 和整包逐字节相同，再比较候选包，63 个条目仅 classes.dex 变化。

### J50c 日志队列与启动参数

r2 的 `system/logging/logd/logd.rc` 将 logdw 声明为带凭据的本地数据报套接字。`system/logging/liblog/logd_writer.cpp` 对非安全日志使用非阻塞发送，写入失败会累计丢弃数。原版 `system/core/rootdir/init.rc` 第 299 行将队列设为 2400。独立断网工具容器默认读到 10，宿主读到 512。没有测量 J50a 实例当时的队列长度。

J50a 观测到原系统进程丢弃 237 条，包管理、首次优化开始和设备通知拒绝码 6 缺失。J50c 在创建断网容器时明确指定原版值，启动及回收前复核网络命名空间和读值。原系统进程的末次事件样本中未见丢弃计数，三个缺失点和 115 条 ART 结果均有记录。此项观察仅覆盖采样窗口及该进程。网络管理服务就绪的真实错误仍可见。

[参数生成器](../nas_profile.py)只输出当前分阶段实验的基础选项。可在主机上单独检查下列示例。实际使用时由外层从可调度集合选择相邻且物理核不同的 CPU 对，核对参数生成成功后将每一行作为一个参数传给 Docker。

```bash
python3 -B aosp/container17/diagnostic/nas_profile.py 0-1
```

固定只读根、断网、私有 cgroup 命名空间、资源限制、队列和六个临时挂载。生成器不执行 Docker 命令。实例标签、镜像、私有资源路径、额外能力和服务启动顺序由隔离试验单独管理。启动后核对实际 CPU 集合、资源限额、隔离边界和宿主参数。撤销时销毁本轮副本，原镜像和新建实例不继承此配置。

## 运行边界与回退

实测使用只读根、无网络、默认 seccomp、2 个 CPU、1 GiB 内存和 512 个 PID 上限。仅测试容器曾使用 SYS_ADMIN、BLOCK_SUSPEND、apparmor=unconfined、nice=40:40、私有可写 system 和 apps 子组及三个临时 Binder 节点。测试不连接宿主显卡、输入或音频设备。这些权限不随代码提交自动授予。

停止本轮临时实例，核对带本轮标签的容器与卷、binderfs、运行目录和私有 cgroup 均已回收。保留原始四分区、Docker 镜像、构建缓存和 Android 16 环境。不得借助设置开机属性或替换后的进程判定启动成功。

## 私有证据索引

以下 SHA-256 标识实测产物及留存记录。源码整理后仍需在同版环境重新验证产物和行为。

| 产物或记录 | SHA-256 |
|---|---|
| Docker 基线镜像 | `37ef40fa8073fa4259926c2e4e91733d57b85b8e803f2bfaffc78c410e8532e7` |
| minigbm 软件后端库 | `bd1ad636159d660d133c301bd1e02d1441f78e4a3ca0e15791b21eb4c78a3eb3` |
| NAS 离线 DNS 库 | `a5c7e1e32e10a9a55020f9189f170a83299480d19ec5faed7f120ee3a60a0834` |
| J29a 用户 0 专用 keystore2 | `009d74038cb6943e6dd350fae93c92e59bcc1b99747cc4db4f8548fbc315dff9` |
| J29a 分阶段脚本 | `c98a4c281503423efff01acb4bc1ccb22d0595e3ba14fbe76dc56d6c4dc81ad0` |
| J29a 系统进程采样 | `cc649a9d91433a3d9874b2d690e68cb3d15ec5cc003d2978626e2d97d71dd66d` |
| J29a 应用查询记录 | `2a08ec7d06c61ca717ec0ca52204a3b37eb33d49c6cbc96ec5b6ad510503c7e9` |
| J46a 开机后探针 | `d043f644e5018ad13449764826826a06207c7d569c35af4512ce0ddd4ed7f64a` |
| J46a 分阶段脚本 | `99c5e1b8e220996925b576a92436dab20174d10461a222f14f4f7f95081a8d03` |
| J46a 退出及回收记录 | `76858ffe6cdc214072510ca53d1c303a66aeb8948c49017c3af07dc644531992` |
| J46a 五进程采样 | `d7694b39a9fcc8c47836d2ec1f6c694593ab72e6b065cecc0546db5bdfe34d29` |
| J46a 唤醒与窗口采样 | `b37e5a91e8e29f0f116193ef32d683b26a73273b897502b8cd7dff6a694b4fde` |
| J46a 锁屏 | `9bac9193a274e083704cefc07196ef000da537f96becf4da880000ce952d26f6` |
| J46a 桌面 | `beb44abb636910eaa24b783a8df74bd7ea403373f3cd5fcfed88901bc15b4085` |
| J46a 桌面复拍 | `035260eac356b6c5fc02e0c202bff1ae458adc892284b55bd0ea22d10cf87045` |
| J48c 临时图层工具 JAR | `ab545b6fee4aea1504e169c235601160bcab605d842eed134f1febf2cc39b406` |
| J48c 色块出现前与撤销后 | `93b19478cff39f5f71d268307407f0c208ae158fd781bfd6c4bd286686ce2b11` |
| J48c 红色图层 | `8e0af47eb213e3fdd1ac596df36653ad5d122b16674c28eea50b9cf6ebde185a` |
| J48c 绿色图层 | `e6ac86228ebb7967ccfee52f89e6bd757b69bd2a32cd82dbdf599dabc0f8cb00` |
| J48c 撤去背景后 | `5e39d210c834592082d01f5d90c776e24f648c4c09ecee70371971b37de30b28` |
| J49a、J50c 输入法服务管理器 | `ca6bb8a38490428a897827ce32d1eb76a72e1b6ef9be91420700f84466d82fcc` |
| J50a、J50c 诊断服务包 | `5da4326f10eea7d5422d97c4ebe01a29c79bb79239d9a59b083474252a33bfc7` |
| J50c 分阶段脚本 | `6c432c69147051044e2d64b1bd0485eeaedc208211ed29d1aa6986f887aaecaa` |
| J45a 测试 installd | `5c5eec61fe8027dac150850771f5cd4bdd6feae7a6ce99ba20b213a6c9dacd9e` |
| J45a 服务管理器 | `d1d9a17d07f4f91547cbf0067eed21ef334026ee8c8411f68ac1713ac9e16139` |
| J44a 服务管理器 | `231fc9d4ee8c567fd0564f5210a6944826ffae0773368d399ffe929c38d61a1f` |
| J43a 服务管理器 | `1557f52569bcdb5aa2b7661e2186ab763af69e751f54ea1f576fadba7d3925b0` |
| J42a 原版小部件 XML | `69aed08347767f009fe5aef9ed239ad91000e5ed56f7bd06d0e83391eb7d7578` |
| J42b 服务管理器 | `f1c6633418fae10c5864429744a7b13c5ad7ee6dbb7a4727d45793e0ca4678d4` |
| J41b vold | `b355ce3845c62084914a2699117862c28fc8d4b6352d174213e8c8922e0164fd` |
| J41b vold_prepare_subdirs | `e2fe784afa9f18c427f712546303a43ad18126d14233991e7bc67a31d7ffd43e` |
| J40a keystore2 | `41370add1162005c334721f51a6c8597332b6def8e2ad5bebf37f5498fd22619` |
| J40a 服务管理器 | `e70dac239e3e89a513ac2389307bbc84cec0d52c4c3e7548ab58453b06024403` |
| J40a 私有 PSI 配置 | `afda3971e165a9bd92f2d3199ffc20110490d3a41bcb58ae9fb99d94e52b8978` |
| J39a 带回调观测与状态读取修复的服务包 | `779dca8af1d3afed3f2f00225fcd4d865026a9fc48d5785f56282eafd448082d` |
| J39a 服务管理器 | `9d9b2f438dd6646d424a75dd7b6ab9ea1f91f5f9ffdfe0cb4df227be446d618b` |
| J36a GPU 统计与内核配置读取运行库 | `fc7281e140db670c5f1c5cdff60140cb280ae7abf105edcf5aa361179254071e` |
| J32a 离线连接服务包 | `dd98b82af7cbb181410836c532bb02e05bc3d9c8bc7d76b6de1c947b119b8b64` |
| J30a 带回调观测的服务包 | `2bcfb799d083b0b53ac75fae70c54e20f051a2b5b7f983e67101abcfe7af4b87` |
| J29a keystore2 私有 libbinder | `b48994d41b87d90d62b74b4832162065b4136ff00cb8f220f3190ff42d2d881f` |
| J29a 服务管理器 | `1d074cab19c7c1deb4b935e30be26db547cb2d9e528f595975ad656aeeaf606e` |
| J28a keystore2 私有 libbinder | `5aea419f5f5a69c463db1cc47f6eb83a01c5fa07014165ab46e1a985a1b3d9a2` |
| J28a 服务管理器 | `013a34ceb977b3500a0ca7f3da2390fbcdb8e015c23c5c8e533e01c8f70427f2` |
| J27b 服务管理器 | `8614aa6f21ff0c4a40e72cd2a476a687e0c93ea695267e82c09a52a2ce1b20be` |
| J27b 离线服务 JAR | `3c541e686b7381d8b552b99a26cf9c5757c066f8f6ac582586d051c313cdae88` |
| J26a 离线服务 JAR | `aef8546488cd991f72c96b9392af4b1cb82d706bea4bda0c0c811f277e87470e` |
| J26a 64 位运行库 | `5750ce51dd2ef7b54ec5c51cf1779c32951f89f19f438734ed6bfd5ad1a602c0` |
| J26a 服务管理器 | `fb8b951e5c3e5d7209d79caaa97ccd8dc828daac708ddeeaa9954aee342fb7c0` |
| J25a 离线服务 JAR | `4a0b5372f2ca118b7413da92b833116ec2e86060fc731cf94831b1da7a8fbc30` |
| J24a 离线服务 JAR | `da844e72c01461c80e21d5b36d9030e4a5f085beab8d18e62b926a0bdf2d858f` |
| J22a 离线服务 JAR | `8b7bceb0dbefbdf4e01cde54dcd639446960b489d45620d75f48cdb63dfb79ea` |
| J21a APEX 服务 | `a36d6eac64c5d2e5fac8dc9009f89ce2181bd7bec74a1b2fd533de093a743852` |
| J20b 服务管理器 | `82cbfed6e48f68b9dfb15ced59c8022c369256578458c19d5181538608dbb425` |
| J20b 软件 Gatekeeper | `3b034fffb69b747e3d56e9c7a54cef09c3a5a1c357868dad792c86f24b308f37` |
| J19a 离线服务 JAR | `d1ffaac77fc64401bd9778a765f887e68529cbb0f36abe8b3c3a55119ae7d349` |
| J17c 画面 PNG | `e56017817fd24843731099cd5d5f3978eaf9ed5e2e75360cca28508822f3478a` |
| J19a 服务管理器 | `72a36bf1834b6a2c7dce4e0da4f307a18bb394dc2035ac5879d30361a522be97` |
| J19a 软件音频模块 | `e34ab9892fa041ee4f49dc4c874b2c0c76550704fea39d299dbdec5217de3340` |
| DNS 与 ART 摘要 | `e4416caed9fda139e998171d6b34cd845b0f062592df12835873ab10cab03a0e` |
| 动态开机标志摘要 | `2ace9634a23bf69d45dd23f0d64dd83c6876e9b01884f0fc4c3f350f9ee7eb77` |
| 软件音频与配套设备摘要 | `4109c0b89d55e0116a3fd868d8d62c8e2c3735844319ef7cf52da65e283fd747` |

## 从分阶段脚本到集成镜像

[集成版](../../desktop/README.md)按 [J52a 和 I 系列台账](../../../../docs/container17/progress.md#nas-离线集成镜像)区分静态构建输入、实例资源和观测。主机不再逐个拉起 Android 服务。启动时 Android init 执行编排、等服务就绪、核对原系统进程并按正常输入路径取得桌面焦点。宿主保留实例资源核验、就绪确认与退出回收。

J52a 的早期 CE 检查在 `cm17.test.art` 触发前执行。原日志显示两个 stat 都因目录缺失失败，空输出恰好相等。该处不再用作身份依据。后续 `app_mirrors.sh` 的源目录和挂载核验，以及用户解锁、桌面窗口和截屏有独立证据。集成入口等 ART 完成后先确认各路径是目录且不是符号链接，再核对设备号与 inode。

I 系列保留 J52a 的闹钟修复及原版锁屏返回值，移除两个测试闹钟和锁屏读取观测。健康检查只读取真实状态。分阶段闹钟实收时间、双色图层切换和输入法交互结果不计作集成版重测。

### 报告后台执行的证据

[12 月 25 日复核](../../../../docs/container17/progress.md#2026-12-25--issue-8-提供者查询与报告复核)仅检查空白实例的事件和文件元数据。I10v 的原 SystemServer 618 有一次外部应用报告线程 EAGAIN、一次入队告警和一次启用的 `system_app_crash` 添加。入队调用线程为 1353，添加线程为 662。添加时间与唯一 5,225 字节成品的文件名时间精确匹配。告警在 post 返回后才写出，比添加晚 1 ms 并不矛盾。线程 662 早先已有 Looper 活动，添加 210 ms 后又处理 ActivityManager 工作，随后多次处理存储事件，未见对应写入错误。

同版 r2 的 ActivityManagerService.java（`ab76cc59…`）由报告任务调用 addText。DropBoxManagerService.java（`25b4292e…`）先记添加事件，写完并关闭临时文件后才经 createEntry 重命名成品。因此单独的添加日志不足以证明写完。I11j 有三次常规添加与三个成品，按时间顺序分别相差 0、0、1 ms。两轮都没有读取正文或验证广播接收方。I10v 的线程、文件与后续事件共同支持后台写入完成，未直接采集线程名与任务返回标记，不能据此认定整轮启动成功。

[主机测试](../../../test_nas_dropbox.py)使用独立的单线程执行器、等待闩和临时标记，核对调用者先返回、原任务只完成一次、告警分配失败后下一个任务仍执行，及错误身份或近似错误文本不进入队列。模拟 Handler 不覆盖 Android 文件系统或真实 Looper 的异常处理。
