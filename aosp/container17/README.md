# Android 17 容器移植

[产品决策](../../docs/adr/0006-container17.md) · [源码锁定及参考构建](../README.md)

**2026-12-16 · [NAS 离线集成镜像](desktop/README.md)已从空白数据自动启动到桌面。** [集成实测](../../docs/container17/progress.md#nas-离线集成镜像)核对五个原进程、产品指纹、动画自然退出及 Launcher3 真实窗口。此前 [J46a 联合测试](diagnostic/nas/README.md#j46a-亮屏与桌面)另有 ART 严格检查和两类闹钟实收。集成版已移除测试闹钟与锁屏读取探针。剩余异常见[阻塞记录](../../docs/container17/blockers.md)。

[应用启动分阶段验证](../../docs/container17/progress.md#nas-断网闹钟与应用联测)使用独立空白卷、断网和只读根文件系统。仍保留完整冷启动十次失败的历史记录。当前验收和下一步见[任务树](../../docs/container17/milestones.md)与[阻塞清单](../../docs/container17/blockers.md)。下文保留各环境当时的结果。

2026-12-15，四分区全量编译和 Docker 导入校验已通过。离线容器中的软件 KeyMint 已接收 40 个模块的摘要，原版 vold 调用成功。[第九次冷启动](#第九次冷启动)因 bpfloader 启动失败关机。[第十次冷启动](#第十次冷启动)已到达双 Zygote 启动阶段，lmkd 反复退出触发关机。当天十次完整冷启动均未通过，分区和 Docker 镜像未写入调试改动。

2026-12-15 19:55 复核原专用云服务器及两块盘均已释放。下文开停机、存储和计费情况仅为历史记录，原机恢复步骤已失效。[J16 迁移验证](#j16-迁移验证)在另一台共享主机执行，配置与旧机不同。

12:32:38 申请启动专用云服务器，12:39:18 核实实例 RUNNING，启动操作成功。当时按负责人要求保留运行并继续按量计费。测试容器和 binderfs 挂载均已清理，源码、增量缓存和诊断目录保留。

12:24:48 请求启动专用编译机进行独立实验，12:29:49 请求软关机，12:30:05 回查实例状态 STOPPED，StopInstances 成功，StopChargingMode 为 STOP_CHARGING。保留 50 GB 系统盘和 500 GB 数据盘，云盘仍计费。测试容器、临时探针镜像及 binderfs 挂载已清理。恢复时核实实例、数据盘挂载和 binder_linux，保留现有编译缓存及诊断目录。

2026-12-14 通过云 API 核实上海二区按量 MA9.2XLARGE64，8 vCPU、64 GB、Ubuntu 24.04 LTS、50 GB 系统盘及 500 GB 数据盘。下单报价 2.62 元/小时，公网出站上限 10 Mbps，另计 0.80 元/GB。

2026-12-15 07:27 通过 CVM DescribeInstances 和 CBS DescribeDisks 复核，500 GB 数据盘的 DeleteWithInstance 为 false，50 GB 系统盘为 true。更正先前的数据盘随实例销毁记录。源码、增量编译目录、四分区和归档位于数据盘。Docker 本地镜像存储位于系统盘。销毁前须另行确认并备份。暂停计算后仍要核对磁盘费用。

## 2026-12-14 主机实测

TAT 下发命令和专用密钥 SSH 均已验证。启动时可用内存约 60 GiB。核对空数据盘序列号和签名后初始化 ext4，已在 fstab 按 UUID 配置挂载，初始可用 487 GiB。12 月 15 日再次开机时已确认数据盘仍挂载在 /srv/cloudmobile。内核 6.8.0-138-generic 已加载 binder_linux，/proc/filesystems 可见 binder。Docker 服务端 29.1.3 使用含测试文件的 tar 完成打包，尚未验证 Android 启动。重启后复查模块。

源码同步使用独立 Git 配置映射到清华 AOSP 镜像，repo v2.74.1 的提交和独立 XML 均已核对。四路并发，单元 cm17-sync，日志 /srv/cloudmobile/logs/sync.log。首次运行出现独立清单 HEAD 警告，见[参考构建说明](../README.md)。须按退出状态和逐仓校验判定是否同步完成。

本次同步期间公网出站上限从 10 Mbps 调至 200 Mbps。编译机使用相同标签和深度 1，在独立临时目录串行抓取三个仓库。清华镜像的 Soong、BoringSSL 和 JUnit 分别用时 11.38、26.12 和 8.77 秒，均匹配锁定提交。中科大镜像的 Soong 用时 20.26 秒，另外两项在 35 秒截止时未完成。样本有限，本轮继续使用清华镜像。网络计数包含其他网卡流量，无法据此判断某个仓库的带宽上限。

在本次编译机上运行 `python3 /srv/cloudmobile/tmp/progress.py --watch` 可每 15 秒查看进度。计数按独立清单与各仓库的 HEAD 对比。仓库大小不同，百分比仅反映匹配的仓库数。退出进度显示不会终止同步。

## 主机准备

1. 使用腾讯云自动化助手核实目标、剩余内存、块设备和挂载。确认数据盘身份且无旧签名、分区和挂载后再初始化。使用 UUID 挂载到 /srv/cloudmobile，核对实际挂载后才写入。
2. 将源码、out 和临时目录放到数据盘，保留增量状态，检查可用空间和 inode。源码同步后用锁定清单核验。构建和运行测试分别记录内核、Docker 版本及 Binder 支持。
3. 独立构建产品，先记录 Soong 规则生成的峰值和退出状态，再记录 Ninja 进度。原参考脚本有 20 GiB 限额，已发生两次 OOM，不能直接用于本产品。

## 四分区打包与验收

在专用 Linux 主机上使用可信的本地构建产物。以下命令用于说明各阶段的输入输出，冷启动已暂停。需要 Python 3、util-linux、GNU tar、e2fsprogs、android-sdk-libsparse-utils。合成测试另需 libcap2-bin，Docker 测试还需静态链接的 /usr/bin/busybox。

```sh
sudo bash aosp/container17/test-pack.sh
sudo bash aosp/container17/test-pack.sh --docker
sudo bash aosp/container17/test-pack.sh --dockerfile
```

[打包脚本](pack.sh) 接受 system、vendor、product、system_ext 四个同版本 ext4 镜像，支持 Android sparse 输入。system 镜像应为 system-as-root，/init 链接指向 /system/bin/init，其他分区挂载点须为空目录。脚本在独立挂载命名空间内只读合并，拒绝运行时目录中的数据，成功后才替换目标文件。输出目录须由调用方独占，预留稀疏镜像展开空间和归档空间。

```sh
sudo bash aosp/container17/pack.sh "${PRODUCT_OUT:?}" "${ROOTFS_CONTEXT:?}/rootfs.tar"
image=$(sudo bash aosp/container17/import.sh "$ROOTFS_CONTEXT/rootfs.tar") || exit 1
sudo bash aosp/container17/smoke.sh "$image" "$PRODUCT_OUT/build_fingerprint-cloudmobile_x86_64.txt"
```

[导入脚本](import.sh) 使用本地 Docker 导入 linux/amd64 镜像，明确 /init 入口，创建未启动的检查容器并导出，交给[镜像校验器](verify_image.py) 校验。检查四个 build.prop、init 架构和可执行位，逐路径比对内容摘要、属主、模式、链接关系、文件能力。校验范围不含 SELinux 标签、时间和 Docker 额外生成的文件。若校验失败，保留候选镜像供排查，不在标准输出返回镜像 ID。

[启动探测](smoke.sh) 只用于专用 Linux 主机上的首次冷启动诊断。每次创建独立的临时 binderfs、只读容器和内存数据卷，不暴露网络，退出后清理。180 秒内检查开机属性、指纹、内核版本、PID 1、KVM 设备缺失、SurfaceFlinger 与显示信息。探测未授予挂载能力。PID 1 提前退出即失败，包括退出码为 0 的情形。脚本保留默认入口以复现首次失败。

在本机型上使用合成 ext4 分区和 sparse vendor 测试。GNU tar 只在第一条文件记录上保存文件能力时，Dockerfile ADD 导出检查失败，直接 docker import 后实测有硬链接的样本丢失 security.capability，无硬链接对照保留。现在由 [归档处理程序](link_metadata.py) 将同一 inode 的原始能力复制到后续硬链接记录。两种路径均已通过合成测试，检查了属主、模式、链接、运行时能力值及 /etc 下的配置访问。容器仅运行静态 BusyBox，禁用网络、使用只读根目录、移除全部进程能力。Dockerfile 路径使用本机旧版构建器。SELinux 标签和 BuildKit 仍待验证。

采集新建容器的 getprop 及本次产品的构建指纹后，运行 `python3 aosp/verify.py container-properties getprop.txt fingerprint.txt`。还须确认容器内无 /dev/kvm、共享宿主内核、PID 1 为 Android init、Binder 调用成功、SurfaceFlinger 有有效显示，检查独立数据卷重启持久性和跨实例隔离。不得复用 Android 16 的可写卷。

## 首轮分区构建

2026-12-14 23:33 同步完成，导出清单核验通过（1086 个仓库），逐仓 git status 干净。校验后将本目录 device 复制为源码树内的 device/cloudmobile/cloudmobile_x86_64。首次构建前可用内存 59 GiB，数据盘可用约 325 GiB。

从源码根目录以相对路径 `OUT_DIR=out/container17` 运行本目录的 build.sh。云端单元 cm17-build-rel 使用 /srv/cloudmobile/src/out/container17，日志为 /srv/cloudmobile/logs/build-rel.log。默认 6 路并发，目标为 cloudmobile_x86_64 cp4a userdebug 的 system、vendor、product、system_ext 镜像。已观察到 Soong 引导阶段，743 步仅统计引导。分区构建、容器适配与开机仍需分别验收。

首次构建使用绝对输出路径，在引导第 743 步处理 continuous_instrumentation_metric_tests 的 perfetto_trace_processor_shell 路径时报告 Path is outside directory。保留原始输出，改用源码根目录下的独立相对路径重试。

第二次构建在 23:58 完成 Soong 引导（14 分 35 秒），随后进入 Make 解析。进程组内存峰值约 57 GiB，交换空间峰值约 10.7 GiB。编译时在 50 GB 系统盘临时增加 12 GiB 交换文件，未写入 fstab。相对路径解决了上次的路径错误。产品指纹文件位于 `$PRODUCT_OUT/build_fingerprint-cloudmobile_x86_64.txt`。

2026-12-15 00:00 通过 Make/Kati。四个镜像均有独立 Ninja 目标，00:01 进入实际编译，初始约 21.1 万步，Siso 会动态调整分母。07:18:27 构建单元正常结束，构建脚本报告耗时 7 小时 34 分 23 秒，Siso 最终报告 202,602 步成功。进程组未发生 OOM。Make 的内核 OTA 警告和 Java 注解警告未中断编译。运行时 VINTF 尚未验证。

| 镜像 | 字节 | 本次 SHA-256 |
|---|---:|---|
| system.img | 1,357,271,040 | `6ab4947e3ec149c6c324a4741ea008fcd385065f4eb654da9a2dfe453d8ece75` |
| vendor.img | 39,071,744 | `659c96c37287e1feeefec0bbf4398de9f76eb913c7f295a8984074ff76dd4ec9` |
| product.img | 447,033,344 | `32fed14b66892097d49497bc27f2f70e0151c29bb64c59a00822023966b05686` |
| system_ext.img | 199,651,328 | `75a3150690306ff87dd2fa49e64e24d69a6d4eb84f726579965459542752db2e` |

首次真实导入后，Docker 导出与源归档有 501 处差异。500 个符号链接的模式变为 0777，另一个 /etc 链接被替换为目录。对照 docker image save 的原始镜像层仍保留这些链接。打包时统一符号链接模式为 0777，将 Android 的 /etc → /system/etc 展开为目录及逐项链接，保留 /system/etc 原文件。hosts、hostname、resolv.conf、mtab 由 Docker 管理。该映射只覆盖打包时存在的配置项。第三次启动发现末级符号链接与 Android 配置读取不兼容，修订版对普通文件改用硬链接，见下文。

沿用原始四分区重新打包，未重新编译。07:23:54 通过 docker import 和 docker export 比对，全部 4,569 条源路径匹配。归档共 2,036,858,880 字节，SHA-256 为 `de1897ec309d22e85eb646b131b9042f77957b59c63c8faeebc5f5e0f1d174af`。云端工作目录为 `/srv/cloudmobile/out/rootfs-20261215.g1kWMa`，通过校验的归档为 `rootfs-docker.tar`，本地 Docker 镜像 ID 见同目录的 `image-id`。首版 `rootfs.tar` 仅留作失败对照。

## 宿主与启动差异

在独立 Linux 挂载命名空间内新建 binderfs 时，初始只有 binder-control 和 features。通过内核 UAPI BINDER_CTL_ADD 创建 binder、hwbinder 和 vndbinder，核对设备号，三者 BINDER_VERSION 均为 8。临时挂载随探测进程退出释放。这只验证了内核设备分配，尚未验证 Android 服务通信。

此 Ubuntu 内核提供 binderfs，未列出 selinuxfs。system/core/rootdir/init.rc 假定 binderfs 已有三个设备。参考 [ReDroid 16 产品](https://github.com/remote-android/device_redroid/tree/f12358e83fef301eee116d7e1d3d4f54e75ec237) 和 [Android 16 补丁目录](https://github.com/remote-android/redroid-patches/tree/a5c70c0dd89c12b5027c902ab4182f31d38f3bb7/android-16.0.0_r2)，未直接套用其安全策略或移植旧版 HAL。

2026-12-15 在同一专用主机做了十次独立冷启动，前三次使用初版校验通过的镜像，后七次使用修订归档导入的镜像。未映射 KVM，未启用特权模式。每次结束后清理测试容器及临时挂载。

1. 07:24 默认 `/init` 退出码 127。核对 system/core/init/main.cpp、Android.bp 和实际二进制，/init 指向 /system/bin/init，构建为 init_second_stage。无参数会触发致命错误。第一阶段 first_stage_init.cpp 的挂载步骤不适用于这个入口。
2. 07:25 在测试容器中追加参数 `second_stage`，仅把私有普通文件挂到容器内 /dev/kmsg 收集启动诊断，宿主内核日志设备未暴露。进入 SecondStageMain，在 PropertyInit 初始化系统属性区时触发致命错误。退出码为 0，未完成开机。独立对照中 tmpfs 创建及映射成功，设置 security.selinux 扩展属性返回 EPERM。
3. 11:55 调试版 init 和启动用 libc 在私有 tmpfs 初始化属性区，创建了两个属性套接字。切换同一挂载命名空间返回 EPERM，读取 /etc/cgroups.json 返回 ELOOP。apexd-bootstrap 无法获取进程安全上下文，触发 reboot,bootloader,bootstrap-apexd-failed。未取得外部 getprop 核验。
4. 12:08:52 使用修订镜像、只读展开的 APEX、单挂载命名空间及 Docker 资源限额。init 生成了 linkerconfig，32 位及 64 位 vendor BoringSSL 自检均以 0 退出。随后 SetMmapRndBitsAction 尝试写入只读的 /proc/sys/vm/mmap_rnd_bits 并触发致命错误。容器退出码 0，未发生 OOM。
5. 12:11:50 保留原版 x86_64 随机化要求，对已满足要求的宿主执行只读核验。两个值为 32 和 16，页大小 4096 字节。docker exec getprop 读到与构建文件一致的指纹，系统版本 17、SDK 37.2，PID 1 为 /system/bin/init，内核与宿主一致，容器无 /dev/kvm。derive_classpath 成功生成 BOOTCLASSPATH 和 SYSTEMSERVERCLASSPATH。servicemanager 以 UID 1000 运行并发出 ready 属性，但 UID 0 和 2000 查询 manager 都返回 not found，正例失败。vold 报告缺少默认 fstab 后继续执行，随后报告 Unable to start VoldNativeService，以 1 退出并触发 reboot,vold-failed。关机时停在 vdc volume abort_fuse，确认失败后由测试端停止临时容器，退出码 137，OOMKilled=false。没有取得 sys.boot_completed=1、Zygote 启动或可用显示证据。

仅凭第五次启动的输出无法区分 Binder 事务失败、服务注册失败与授权判定错误，也不能把缺少 fstab 直接认定为 vold 失败原因。到达五次上限后暂停，负责人先批准[独立跨进程对照](#binder-跨进程对照)，再批准接入调试构建和单次冷启动。不得用跳过 vold、伪造 ready 或修改开机属性代替验收。

## 第六次冷启动

2026-12-15 12:37:04 至 12:38:45，共 101 秒。使用同一 r2 产品、同一云主机内核及相同的 UID 规则。复核归档与 40 个 APEX 的摘要。调试版 init、bootstrap libc、三份 RC 与第五次逐字节一致，原版 libbinder 和 libselinux 未改动。一次性容器只读、无网络、无 KVM、未启用特权模式。

| 检查 | 证据与结果 |
|---|---|
| 版本与初始化 | 产品指纹一致，SDK 37.2，PID 1 为 /system/bin/init，内核 6.8.0-138-generic 与宿主一致，两个类路径均生成 |
| 管理器 | UID 1000 自注册获准。ready 为 true，root 在容器内外两次查询 manager 均找到服务，UID 2000 查不到，服务端确认拒绝该 UID |
| 真实 vold | UID 0 注册 vold 获准。启动执行到了 VendorVoldNativeService::try_start，说明前一项 VoldNativeService::start 已返回成功。随后报 Unable to start VendorVoldNativeService，进程退出码 1，触发 reboot,vold-failed。关机时再次拉起的 vold 也退出。未获得稳定的 Service vold: found |
| 其他异常 | logd 写 ro.logd.kernel 被调试属性规则拒绝，之后收到 SIGABRT。缺少直接的崩溃位置，不能断定两者存在因果关系。关机期间 ueventd 也收到 SIGABRT |
| 完整开机 | 未观察到 Zygote、system_server、有效显示或 sys.boot_completed=1。Android init 主动结束，退出码 0，OOMKilled=false。探测脚本按提前退出返回 1 |

对照锁定的 `system/vold/main.cpp` 和 `VendorVoldNativeService.cpp`，框架清单声明了 `android.system.vold.IVold/default`，服务管理器记录 UID 0 查到了这项声明。此时 try_start 会调用 addService。使用第六次保留的权限表在主机编译静态断言，确认 UID 0 可以注册 vold，但不能注册上述完整接口名。该规则冲突与退出位置吻合。本次专用审计只记录 manager 和 vold，未直接记录第二个接口的 IPC 返回值。

## 第七次冷启动

2026-12-15 12:47:48 至 12:48:15，共 27 秒。沿用第六次的 Android 17 QPR2 r2 修订镜像，核对归档和 40 个 APEX 包摘要。启动前预读 14 条构建命令耗时 6.9 秒。因属性检查有变更，未使用 `--reuse-bootstrap`。增量重建调试版 init、bootstrap libc 和 servicemanager 耗时 31.5 秒。原始分区、镜像和 logd 二进制保持不变。回退时可撤下覆盖文件或恢复第六次独立调试目录。

### 变更与对照

- [服务授权](diagnostic/service_policy.h)只为 UID 0 增加完整名称 `android.system.vold.IVold/default`，保留现有 manager、vold 和其他服务规则。第六次的策略未通过新增正例。第七次通过该正例，并拒绝 UID 1000、1017、2000、10000 及名称缺少实例、大小写变化、其他实例、额外后缀等输入。审计覆盖两个 vold 名称。
- 单独以 UID 1036、移除全部能力、只读根目录、同版 APEX 和私有普通文件作为 /dev/kmsg 运行原版 logd，复现 `cap_set_proc() failed: Operation not permitted`。该实验未启动 init，使用 logd 默认审计开关，无法追溯确认第六次的具体崩溃栈。锁定的 `system/logging/logd/main.cpp` 中，DropPrivs 按内核日志、审计开关尝试保留相应能力，设置失败会终止服务。
- [调试 RC](diagnostic/prepare_rc.py)在启动 logd 前由 init 设置 `ro.logd.kernel=false` 和 `ro.logd.auditd=false`。移除审计调速服务及其触发器，保留用户空间套接字与重启时清除 ready 的规则。未开放宿主内核日志或增加 SYSLOG、AUDIT_CONTROL。[属性检查](diagnostic/second-stage.patch)仅新增 UID 1036 写入 `logd.ready=true`，编译期反例包括其他属性名、值和 UID。探针不设置属性。

### 本次实测

| 检查 | 结果 |
|---|---|
| 环境与 Binder | 根目录只读，无网络、特权模式或 KVM。指纹匹配，SDK 37.2，PID 1 为 /system/bin/init，内核与宿主一致，类路径成功生成。manager 自注册、UID 0 查询成功，服务端明确拒绝 UID 2000 查询 |
| 两个 vold 接口 | UID 0 对两个名称的 add 和 find 均获准，两个 `service check` 均返回 found。vold 为 running，vdc checkpoint prepareCheckpoint 返回 0。仍缺默认 fstab，未触发 vold-failed，未验证存储持久性 |
| logd | PID 22，running，两个采集开关均为 false，ready 为 true。向 main 缓冲区写入独立标记并通过 logcat 读回，往返前后 PID 相同。没有观察到 logd 的 SIGABRT。仅有本次短时运行证据 |
| 退出路径 | post-fs-data 中 `vdc keymaster earlyBootEnded` 等待 `android.security.maintenance`。keystore2 收到 5 次 SIGABRT。原版 `system/core/init/service.cpp` 按 `++crash_count_ > 4` 触发关键服务致命错误，消息显示阈值 4。PID 1 提前退出，退出码 0，未发生 OOM，[启动探测](smoke.sh)正确返回 1 |
| 未通过 | 未观察到 Zygote、system_server、SurfaceFlinger 或 `sys.boot_completed=1`。未进入最终显示验收，也未完成开机后服务复查 |

### 后续定位依据

1. UID 1017 写 `keystore.crash_count` 被拒。锁定源码 `system/security/keystore2/src/metrics_store.rs` 的更新函数仅记录写入错误。当前不能据此判定 SIGABRT 原因。下一步应优先采集首个 keystore2 panic 的定向日志。
2. 四分区和展开 APEX 的服务清单中未找到默认 KeyMint 或 Keymaster 实例。对照 `keystore2/src/service.rs` 和 `globals.rs`，创建必需的安全级别需要获得设备，未声明默认 KeyMint 时会尝试注册 `android.security.compat`。静态断言确认 UID 1017 当前不能注册该名称。本次未采集该调用的返回值，也未确认兼容服务能提供所需设备。另需核实预展开 APEX 与模块信息上报的时序。
3. system_suspend 的 RC 要求 BLOCK_SUSPEND，init 设置能力失败。该问题单独记录。没有调整宿主权限或关闭关键服务保护。

## 软件 KeyMint 独立对照

仅用于隔离的 x86_64 userdebug 调试容器。AOSP 的 Rust 参考实现将密钥处理代码放在 HAL 进程内，**没有硬件隔离**。只使用一次性数据，禁用网络。未使用真实用户密钥，未测试应用签名、验签、持久化或硬件证明。

本次从同版 `hardware/interfaces/security/keymint/aidl/default` 选择 `android.hardware.security.keymint-service.nonsecure`。沿用锁定产品的 Ninja 图和 Siso 缓存，离线 6 路构建中间目标，192 步、78.5 秒，二进制 SHA-256 为 `dc4256db24df21568214a6a02dec19afce21bddd7ae7ecb2acea67a8e32ca7ef`。只重编调试版 servicemanager 用时 9.4 秒。init、bootstrap libc、三份 RC 与第七次一致，原四分区及归档摘要未变。

[准备程序](diagnostic/keymint.py)检查四分区和 APEX 中的身份冲突，用独立的 UID/GID 2900 替换原 RC 的共享 nobody。产品没有 vendor 主清单，本次用同版 assemble_vintf 合并三个设备片段，核对该版本冻结的四个默认接口。调试版[授权表](diagnostic/service_policy.h)只允许该 UID 注册这四个精确名称，未授予查询或枚举服务权限。编译期验证其他 UID、近似名称、StrongBox 和跨服务注册的拒绝。未开放 android.security.compat。

在专用编译机的 AOSP 根目录执行。下列命令记录复现方法。`work` 为专用输出目录，`debug` 是已准备好同版 APEX 和新调试管理器的独立目录，`scripts` 为本目录的绝对路径。构建前核对内存、存储和既有构建缓存。完整冷启动需单独确认。

```bash
out=out/container17
target=android.hardware.security.keymint-service.nonsecure
km=hardware/interfaces/security/keymint/aidl/default
bin="$out/soong/.intermediates/$km/$target/android_vendor_x86_64/$target"
mkdir -p "$work/siso" "$work/tmpsiso"
export OUT_DIR="$out" TOP="$PWD" ANDROID_BUILD_TOP="$PWD" TMPDIR="$work/tmpsiso"
export JAVA_HOME="$PWD/prebuilts/jdk/jdk21/linux-x86" LANG=C.UTF-8 LC_ALL=C.UTF-8
export PATH="$PWD/prebuilts/build-tools/path/linux-x86:$JAVA_HOME/bin:$PATH"
prebuilts/siso/linux-x86/siso --log_dir "$work/siso" ninja -offline -d keepdepfile -d keeprsp \
    --local_jobs 6 --log_dir "$work/siso" --trace_json= --build_pprof= \
    --config_repo_dir="$out/siso_config" -f "$out/combined-cloudmobile_x86_64.ninja" "$bin"
python3 -B "$scripts/diagnostic/keymint.py" "$debug"
sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$debug" control
sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$debug" hal
sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$debug" paired
```

[独立测试](test-keystore.sh)使用最小 init 规则、每次独立的 binderfs 和空白 /data，不触发框架启动。三条测试分别记录结果。对照组应返回非零并核实具体失败证据。

| 组别 | 结果 |
|---|---|
| control | 不挂载软件 HAL。同版 keystore2 注册 android.security.compat 被拒，尝试连接约 5 秒后得到 NAME_NOT_FOUND。创建必需的安全级别失败，在 keystore2_main.rs 第 113 行 panic，收到 SIGABRT。该复现与第七次现象相符 |
| hal | UID 2900 注册 KeyMint、远程配置组件、安全时钟、共享密钥四个默认接口。两次独立查询均找到四个接口 |
| paired | UID 1017 查询到默认 KeyMint 并完成六个服务的注册。两次查询间隔 6 秒，十个接口均找到，进程 PID 不变。shell 负例通过。crash_count 写入和 compat 注册仍被拒，服务未再崩溃 |

## 第八次冷启动

负责人批准在对照确认注册后执行一次完整冷启动。2026-12-15 13:04:27 至 13:07:28，使用 [smoke.sh](smoke.sh) 的第四个参数 `--keymint` 将三项覆盖只读挂入临时容器。限时 180 秒，清理时 PID 1 仍在运行，未发生 OOM，脚本超时返回 1。已清理容器及 binderfs。回退可恢复第七次调试目录并省略该参数。

| 核验 | 证据 |
|---|---|
| 原有基线 | 产品指纹、SDK 37.2、PID 1、宿主内核、无 KVM、类路径、manager 正反例、两个 vold 服务和 logd 日志往返均通过 |
| 软件 KeyMint | 四个接口均有授权和查询记录，实际调用 getHardwareInfo 返回 Rust 参考实现，AIDL 版本 V5。尽管该实现报告 TrustedEnvironment，源码明确其处理代码与 HAL 同进程。vendor 安全补丁日期为空，发送 HAL 环境信息出现日期解析错误，未填入推测的日期 |
| keystore2 | 共享密钥协商成功，主服务和五个附属服务均完成注册。PID 67、HAL PID 68 在多次采样中保持不变，无 keystore2 SIGABRT。两者的有效 Linux 能力集均为空 |
| 真实调用 | vdc keymaster earlyBootEnded 用时 10.022 秒、退出码 0。vold 日志却明确指出 IKeystoreMaintenance 描述为空，未能调用 earlyBootEnded。VoldNativeService.cpp 的该路径最终返回 Ok，不能据退出码判定调用成功 |
| 后续状态 | ro.casefolding.adjusted=1。apexd.status、keystore.module_hash.sent、odsign 和开机属性均未就绪。无 Zygote、system_server 或有效显示。system_suspend 仍缺 BLOCK_SUSPEND |

**第八次结束时的两个待验证问题**见下文。后续独立实验没有运行完整启动流程。

1. Binder 服务能查到，但六个 keystore2 服务中五个的描述为空。它们均设置了 `set_requesting_sid: true`。使用默认 BinderFeatures 的 legacykeystore 及四个 KeyMint 接口都返回了正确描述。该差异提示应对普通 Binder 对象单独做有无 SID 的事务对照，尚不能据此认定驱动根因。启动期间补充的[描述检查](diagnostic/keymint.sh)已在本次实例的结果和合成正例上分别验证，尚未运行包含新检查的下一次完整启动。
2. 40 个 APEX 已只读展开，apexservice 查询不到。keystore2 日志显示正在等待 apexd.status。锁定源码 `system/security/keystore2/src/maintenance.rs` 要求收到 activated 后读取 IApexService.getActivePackages 并实际提交模块信息，才上报 keystore.module_hash.sent。调试 init.rc 中等待点之前的 train-info 目录已创建，之后的 bootanim 目录未创建，和该等待点一致。没有手工设置 ready、模块上报或开机属性。

## 普通 Binder 对象对照

2026-12-15 在第八次的宿主与 r2 镜像中单独运行[双对象实验](diagnostic/binder_objects.h)。管理器固定使用 EXT 零标志、UID 1000。同一 UID 1017 进程发布两个回显对象，只有请求事务 SID 的设置不同。两轮分别交换对象顺序和服务名，UID 0、1000、1017 分别经管理器和无 SID 工厂取回对象。各轮使用新的 binderfs 和容器。

| 普通对象 | 准确的接口描述 | 随机回显及调用者 UID、PID 一致 | 服务端 |
|---|---:|---:|---|
| 请求 SID | 0/12 | 0/12 | 未收到事务。客户端两种事务均为 FAILED_TRANSACTION（-2147483646） |
| 不请求 SID | 12/12 | 12/12 | 两条路径各成功 6 次 |

UID 2000 查询 8 次均被拒绝。脚本因故障组返回 1。结果将当前环境的差异定位到普通对象的 SID 请求，未定位具体内核函数。管理器注册实验见[跨进程对照](#binder-跨进程对照)。在同版 AOSP 源码根目录，以本目录的绝对路径作为 `scripts`，以已核验归档目录作为 `cfg`，在新的私有目录 `work` 中复现。

```bash
binary=$(python3 -B "$scripts/diagnostic/build_binder_aidl.py" "$work")
sudo bash "$scripts/test-binder-ipc.sh" --objects "$(cat "$cfg/image-id")" "$cfg/apex" "$binary"
```

## 离线维护接口独立验证

仅适用于锁定的 Android 17 QPR2 r2 x86_64 userdebug、原始四分区和指定的离线调试环境。独立测试只启动 init、日志、服务管理器、软件 KeyMint 和 keystore2，使用独占的 binderfs、空白 tmpfs 数据、禁用网络、只读根和只读覆盖。没有运行 vold、apexd、Zygote 或 system_server。

- [构建工具](diagnostic/build_maintenance.py)核对原版 maintenance.rs 和 globals.rs 摘要，在临时副本应用[补丁](diagnostic/maintenance.patch)。复用 Ninja 命令及现有响应文件，重编 AIDL 客户端、两个 Rust 库及 keystore2。最终构建耗时 66 秒。未改系统源码中的 keystore2、全局 libbinder 或 libselinux。
- [离线开关](diagnostic/offline.rs)要求指定参数、产品、宿主条件、挂载方式、固定 VINTF 与软件 HAL 摘要。仅维护对象停止请求 SID。只允许真实 Binder 事务的 UID 0 调用 earlyBootEnded，其他八个维护方法和 dump 均拒绝。容器中所有 UID 0 进程都有该单项权限，无法据此识别 vold。禁止使用真实应用和持久密钥数据。
- [清单验证](diagnostic/module_inventory.py)核对 28 个 CAPEX 和 12 个 APEX 的包摘要、内层及展开后的 manifest、aprotoc 与 deapexer 结果和 XML 活动条目。system 38 个、system_ext 和 vendor 各 1 个。启动时再核对 XML、实际目录集合和全部内部清单。按 r2 的 ModuleInfo 排序独立生成 DER，与原版 Rust 编码逐字节相等。长度 1,262 字节，SHA-256 为 `912f1937669b87520d7a0c3597ce75d82cf4d9317a38a58aa1a0966fc4d86de4`。
- 首次调试调用中，默认 KeyMint 已接收摘要，随后未声明的 StrongBox 转向 android.security.compat，查询得到 NAME_NOT_FOUND。keystore2 panic，客户端收到 DEAD_OBJECT，未写成功属性。下一次构建因 globals.rs 补丁上下文不符在编译前停止。按原源码修正上下文，保留零模糊匹配。最终仅在已核验部署且实时 IKeyMintDevice 声明恰为 default 时，为缺少的 StrongBox 返回原生 HARDWARE_TYPE_UNAVAILABLE。保留已声明设备的错误，未授权 compat 注册。

### 实测与边界

| [独立测试](test-keystore.sh) | 2026-12-15 结果 |
|---|---|
| stock、unmarked | 原版和不传开关的增量版均能查到维护服务。ping 返回 FAILED_TRANSACTION，描述为空，没有提交模块。两组均复现预期故障 |
| offline | 维护对象描述正确，ping 和[类型化 AIDL](diagnostic/maintenance_client.rs)调用成功。UID 0 调用 earlyBootEnded 后软件 KeyMint 记录 early boot ended。日志依次出现 DER 摘要、默认设备 setAdditionalAttestationInfo 成功、keystore2 自行写入 keystore.module_hash.sent。前后两次采样间隔 6 秒，PID 不变，未发生 OOM |
| 权限检查 | UID 2000 查询被拒。UID 1000、1017 调用 earlyBootEnded 均得到 EX_SECURITY。UID 0 调用 getAppUidsAffectedBySid 也得到 EX_SECURITY。未逐一调用其余维护方法。离线组未尝试查询或注册 compat |
| reject-vintf、reject-apex | 在各自的临时副本中加入 StrongBox 声明，或改变一个内部 apex_manifest.pb。两次均由预检拒绝并终止 keystore2，未注册其服务，未上报。此处未测试真实 StrongBox |
| missing-hal | 保留正确的清单和二进制，仅不启动默认 HAL。原版 6 次查询都返回 NAME_NOT_FOUND，约 61 秒后放弃。keystore2 记录模块提交失败并 panic，未注册兼容服务，未写成功属性 |

首次成功组发现 watch_boot_level 读取失败。对比同版 init.rc 后，最小规则仅补上 earlyBootEnded 之前的 `setprop keystore.boot_level 30`。复测确认监控线程实际读到 BootLevel(30)，没有执行后期的级别推进。未手动设置 apexd.status、keystore.module_hash.sent 或 sys.boot_completed。keystore.crash_count 写入仍被拒，未扩大授权。

**仍有四个对象返回空描述**，分别是 IKeystoreService/default、android.security.apc、android.security.authorization 和 android.security.metrics。legacykeystore 正常。保留完整启动中对维护接口和主服务描述的双重检查。独立结果不覆盖真实 vold 调用链、在线 APEX、应用密钥生命周期、硬件保护或显示。下一次完整冷启动尚未获准。

### 复现维护接口验证

使用同版源码、原构建目录与第八次的调试文件。在 AOSP 根目录将 `PRODUCT_OUT` 指向原产品目录，`debug` 指向含软件 KeyMint 的第八次调试目录。使用新的私有目录 `work` 保存输出。以下步骤不重建分区。

原四分区中的 vendor 日期为空。独立产品现在使用 `VENDOR_SECURITY_PATCH = $(PLATFORM_SECURITY_PATCH)`。分别在该行加入前后的对应源码副本中运行以下命令，`run` 分别为 before、after。保留原有缓存，已保存的同版两份结果可直接复用。

```bash
export TARGET_PRODUCT=cloudmobile_x86_64 TARGET_RELEASE=cp4a TARGET_BUILD_VARIANT=userdebug
export OUT_DIR="$work/dumpvars" LANG=C.UTF-8 LC_ALL=C.UTF-8
build/soong/soong_ui.bash --dumpvars-mode \
    --vars='TARGET_PRODUCT PLATFORM_SECURITY_PATCH VENDOR_SECURITY_PATCH BOOT_SECURITY_PATCH ADDITIONAL_VENDOR_PROPERTIES' \
    > "$work/$run.vars"
```

[生成脚本](diagnostic/vendor_patch.py)检查产品、日期及其他属性完全一致，只替换原先为空的 vendor 日期。实测变为 2026-12-05，软件 KeyMint 读到 os_version=170000、os_patchlevel=202612、vendor_patchlevel=20261205。没有独立 boot 镜像，保留缺少 boot 补丁属性的原版回退行为。该覆盖只适用于本次旧归档，未升级宿主或重新打包镜像。

```bash
set -euo pipefail
sudo sha256sum -c "$cfg/rootfs.sha256"
sudo tar --warning=no-unknown-keyword -xOf "$cfg/rootfs.tar" ./vendor/build.prop | cmp - "$PRODUCT_OUT/vendor/build.prop"
image=$(cat "$cfg/image-id")
fixture="$work/spl"
mkdir -m 700 "$fixture"
cp -a "$debug"/{init,logd.rc,keystore2.rc,libc.so,servicemanager,keymint} "$fixture/"
ln -s "$cfg/apex" "$fixture/apex"
python3 -B "$scripts/diagnostic/vendor_patch.py" "$PRODUCT_OUT" "$work/before.vars" "$work/after.vars" "$fixture/vendor-build.prop"
PYTHONPATH="$(dirname "$scripts")" python3 -B -m container17.diagnostic.build_maintenance \
    "$work" "$cfg" "$fixture" > "$work/maintenance.build"
stage=$(head -1 "$work/maintenance.build")
for mode in stock unmarked offline reject-vintf reject-apex missing-hal; do
    sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$fixture" "$mode" "$stage"
done
```

每组独立创建和销毁容器与 binderfs。负例要求观测到指定错误，超时或其他错误均按失败处理。回退时撤下临时二进制和属性挂载，沿用第八次原始目录。未启用调试参数时维护服务沿用原版 SID 及权限路径。要恢复原有产品配置，可在下一次构建前撤回独立产品中的 vendor 日期赋值，并同步复核启动验证要求。

## 原版 vold 独立验证

2026-12-15 在上节的独立环境复用 r2 服务与镜像，给维护接口的现有审计补充 Binder 调用者 PID。权限判定保持原样。增量构建约 68 秒。每组使用独占 binderfs 和空白数据目录。未挂载维护测试客户端。核对容器内 vdc、vold 和 vold.rc 与原产品的 SHA-256 一致，/sys 只读，/dev 无块设备。未启动系统框架。

在 AOSP 根目录延用上节 `fixture` 和本次含 PID 日志的 `stage`，另行构建[只读客户端](diagnostic/keystore_probe.cpp)。以下命令使用独立服务测试入口。

```bash
binary=$(python3 -B "$scripts/diagnostic/build_binder_aidl.py" --keystore "$work")
install -m 0755 "$binary" "$fixture/keystore-probe"
for mode in vold-stock vold-unmarked vold-offline; do
    sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$fixture" "$mode" "$stage"
done
```

[调用检查](diagnostic/vold.sh)通过容器内 UID/GID 1000 执行同版 init.rc 中的 `vdc keymaster earlyBootEnded`。核对命令窗口内的服务查询、调用者 UID 与 PID、软件 KeyMint 实际记录、keystore2 的响应顺序及服务存活情况。

| 组别 | vdc 退出码 | 维护接口及 KeyMint 结果 |
|---|---:|---|
| 原版、增量版未启用开关 | 均为 0 | vold 记录无法连接维护接口，未见软件 KeyMint 执行。复现第八次失败 |
| 离线调试版，两次独立运行 | 均为 0 | UID 1000 查询 vold，UID 0 查询维护接口。调用方 PID 均与各自容器中 vold 的 PID 25 一致。每组恰有一次授权、一次软件 KeyMint 执行及一次成功响应。BootLevel(30) 与模块提交通过 |

单独运行维护测试客户端验证权限回归，UID 1000 和 1017 直调被拒，UID 0 调用其他测试方法被拒。PID 仅用于核对观测结果，当前授权仍适用于容器内所有 UID 0 进程。vold 找不到默认 fstab 后按源码继续，未验证实际分区挂载或用户存储。未改变 keystore.crash_count 的限制。

### 四个对象和后续依赖

在每个离线 vold 测试组，UID 0、1000、1017 各自能找到全部六个服务。主服务、APC、authorization、metrics 的 ping 及 INTERFACE_TRANSACTION 各 12/12 次返回 FAILED_TRANSACTION。维护接口与 legacykeystore 的两种事务各 6/6 次成功，描述与 AIDL 完全一致。UID 2000 的六次查询均被服务管理器拒绝。探针只用管理器查询、ping 和描述事务，复现故障的返回值不计入开机达标条件。

锁定的 `system/vold/Keystore.cpp` 中 earlyBootEnded 只取维护对象。后续 `system/security/ondevice-signing/KeystoreKey.cpp` 的初始化依赖主服务、getSecurityLevel 和实际密钥操作。本产品 system/build.prop 中 ro.apex.updatable=true。核对 `odsign_main.cpp` 发现错误清理路径也会写入 odsign.key.done 和 odsign.verification.done，同时写入 odsign.verification.success=0。后续验证须区分结束和成功。odsign.rc 还声明 SYS_NICE。本轮未运行 odsign、变更能力、停用这四个对象的 SID 请求或授权其业务方法。

ReDroid 的 [Android 17 PR #8](https://github.com/remote-android/redroid-patches/pull/8/files) 和 [PR #7](https://github.com/remote-android/redroid-patches/pull/7/files)在 frameworks/native 的公共 Binder 实现中关闭 SID 请求、使用固定调用上下文，并修改 external/selinux 中的访问检查。对照本项目 r2，Parcel.cpp 在发送普通对象时根据 isRequestingSid 决定是否请求安全上下文。Rust 的 ThreadState::with_calling_sid 经 AIBinder_getCallingSid 读取 IPCThreadState。宿主未启用 SELinux 时原版 checkAccess.c 已有成功返回路径，但 keystore2 的 utils.rs 会先检查是否存在调用上下文。以上公共修改未应用到本产品。

回退时停用独立测试挂载即可。之前的实验目录、原分区、镜像和冷启动验收脚本均保留。

## keystore2 进程内的 Binder 对照

2026-12-15，Android 17 QPR2 r2 x86_64 userdebug。上节使用原版 libbinder 的四个服务都能注册，调用者却无法读取接口描述。本次单独验证在公共 Binder 代码里集中处理这四个对象的可行性。测试仅使用空白 tmpfs、软件 KeyMint、只读 APEX、独占 binderfs 和无网络的独立服务容器。

[构建程序](diagnostic/build_binder_metadata.py)核对 Binder.cpp 摘要，从已有构建图重编这一个源文件的副本并重链接 x86_64 库，最终一次约 11 秒。[服务脚本](diagnostic/binder_metadata.sh)只给 keystore2 设置私有库路径。通过进程命名空间 PID、可执行文件、库映射设备号和 inode，以及文件摘要核对实际加载结果。vold 和 servicemanager 继续使用产品库，三个进程的 libselinux 均与产品一致。没有设置固定调用上下文、修改内核、替换系统库或将覆盖写入镜像。

[补丁](diagnostic/binder_metadata.patch)在设置 SID 请求时给符合[限定条件](diagnostic/binder_metadata.h)的对象加上只读限制，并省去其事务安全上下文请求。限制随对象保留。只允许空载荷同步 ping 和接口描述事务。其余请求在 BBinder 分发前返回 PERMISSION_DENIED。前置条件包括独立开关、离线版命令行、UID 和有效 UID 均为 1017、产品、构建类型和容器环境。原离线版仍在服务注册前核对只读挂载、VINTF 和 APEX。没有改变原维护接口的单项授权。

| 独立对照 | 结果 |
|---|---|
| 原版库加离线版 keystore2，或私有库未开兼容开关 | 主服务、APC、authorization、metrics 可查询。三个身份的 ping 和描述查询各 12/12 返回 FAILED_TRANSACTION |
| 私有库有开关但无离线参数 | 四个对象与维护接口均复现事务失败。legacykeystore 正常 |
| 同时启用离线参数和兼容开关 | 两个独立容器分别验证 UID 0、1000、1017。四个对象的 ping 和精确描述各 12/12 成功，计入维护与 legacykeystore 后各 18/18 成功。UID 2000 的六项查询均被拒 |
| 同进程非目标对象 | 名称为 metrics 接口加后缀的本地对照对象经 Parcel 序列化后仍带安全上下文标志，未发布到服务管理器 |
| 独立维护客户端及真实 vold | 维护接口的非 root 调用与另一测试方法被拒。原版 vdc → vold → 维护接口 → 软件 KeyMint 仍成功。40 个模块摘要、BootLevel(30) 和服务 PID 均通过核对 |
| VINTF 声明变更、单个 APEX 清单损坏 | 各自在注册和模块提交前按预期失败 |

[客户端](diagnostic/keystore_probe.cpp)对照生成的四份 Rust AIDL 事务表。每轮三个身份向 22 个业务事务号发送不含参数和接口令牌的请求，共 66 次明确拒绝。另有 60 次拒绝，覆盖版本和哈希事务号、dump、带载荷的 ping 和描述请求。[核验程序](diagnostic/metadata_evidence.py)将每条请求的真实 UID、PID、接口、事务号和决策与服务端审计配对，要求未提供 SID。上述计数不包含真实业务执行，也未通过异步单向事务推断成功。

### 安全级别子对象与原版 odsign

2026-12-15 复用现有构建缓存，增量构建私有库和[独立客户端](diagnostic/level_probe.cpp)。后者使用 checkService 和 V1 C++ AIDL 库。原版 odsign 仍使用 getService。在上述条件之外，只有打开 keystore2 进程内的 `CM17_BINDER_LEVEL=1`，才允许来自其他有效 PID、真实 UID 0 的同步 `getSecurityLevel(TRUSTED_ENVIRONMENT)`。对照原版序列化结果核对接口令牌及全部参数，不接受附带对象。该授权适用于满足条件的 UID 0 进程，不能区分 odsign 与其他 root 客户端。

| 独立模式 | 实测与判据 |
|---|---|
| vold-level | 关闭子对象开关，AIDL 请求得到 PERMISSION_DENIED，无句柄 |
| vold-child | 三个独立实例均获取真实远程子对象，ping 和描述正确。每轮 UID 1000、1017 和六种错误请求均被拒绝。子对象只响应空载荷同步元数据请求，六个业务方法及边界合计 13 项拒绝。单向事务按服务端记录确认。原四对象的 24 次元数据请求和 126 次拒绝仍匹配 |
| vold-odsign-control、vold-odsign-denied | 同版原程序以 UID 0、GID 1000 独立执行。关闭开关时父接口事务 1 被拒。启用后该请求获准，同一 PID 的 getKeyEntry 与 generateKey 分别在父、子接口的事务 2 被拒。两组退出码 255 |
| vold-odsign-stock-rc | 由 init 读取原版服务声明。容器缺少 SYS_NICE，cap_set_proc 失败，子进程在 exec 前退出 6。三个状态属性都保持为空 |
| vold-odsign-empty-rc | 只将原声明改成显式空 capabilities。按 init 子 PID、可执行文件和进程状态核对 UID/GID、禁止提权和五组空能力。原版进程主动请求 ctl.stop，init 随后给同一 PID 发送 SIGKILL。两个 wait_for_prop 后的目录都已生成 |

[独立实验](diagnostic/odsign.sh)只使用空白临时数据。进程实际执行后均上报 `odsign.key.done=1`、`odsign.verification.done=1` 和 **`odsign.verification.success=0`**。签名验证失败。r2 的 system/security/ondevice-signing/odsign_main.cpp 在失败清理中也会发出完成信号，frameworks/base/core/jni/AndroidRuntime.cpp 在验证未成功时增加 -Xdeny-art-apex-data-files。本次没有开放密钥生成、导入、删除、签名或认证操作，未验证真实应用数据。

### 复现及回退

在 AOSP 根目录使用同版可信构建缓存。按上两节在新工作目录中准备独立 `fixture`、含调用者 PID 的 `stage` 和本版 keystore-probe。运行下列命令，负例以复现指定拒绝为通过条件。

```bash
set -euo pipefail
builder="$scripts/diagnostic/build_binder_metadata.py"
library=$(python3 -B "$builder" "$work")
client=$(python3 -B "$builder" --level-client "$work")
mkdir -m 700 "$fixture/metadata"
install -m 0755 "$library" "$fixture/metadata/libbinder.so"
install -m 0755 "$client" "$fixture/level-probe"
for mode in vold-stock vold-unmarked vold-offline vold-inactive vold-no-offline \
            vold-metadata vold-level vold-child metadata metadata-reject-vintf metadata-reject-apex \
            vold-odsign-control vold-odsign-denied vold-odsign-stock-rc vold-odsign-empty-rc \
            vold-odsign-schedule; do
    sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$fixture" "$mode" "$stage"
done
```

每组结束时自动移除临时容器及 binderfs。使用 `vold-offline` 即回到上节的原版库对照。只验证服务时不执行 smoke.sh。

## 第九次冷启动

2026-12-15 14:19:45 至 14:19:46，独立实验通过后按单次授权执行。核对四个原分区摘要，沿用原镜像与只读 APEX。[启动脚本](smoke.sh)的 `--offline MAINTENANCE_DIR` 在第八次调试配置上增加单行 vendor 日期修订、离线 keystore2 及其私有库、子对象查询和空能力 odsign。全部改动限于临时挂载。退出后清理容器和 binderfs。

- 40 个模块的 DER 为 1262 字节，摘要与独立对照一致。软件 KeyMint 确认接收，keystore2 上报成功。真实 vold 的 PID 和维护调用一致，earlyBootEnded 成功。derive_classpath 与 art_boot 退出 0，odsign 密钥等待约 5 毫秒后通过。实例退出过早，未单独取得此轮的签名验证结果。
- derive_sdk 以 UID 9999 写 build.version.extensions.r 被拒，init_user0 的 vdc 退出 25。后者记录 reboot suppressed。两项均未解决。
- 实际加载的 com.android.tethering/etc/netbpfload.35rc 要求 1 GiB memlock，容器对照的硬上限为 8 MiB。bpfloader 子进程设置限制失败，退出 6。reboot_on_failure 触发 reboot,bpfloader-failed，随后才停止 vold。未进入 zygote-start，无 OOM。不能通过提高内存总量解决此项资源上限差异。

## 第十次冷启动

2026-12-15 14:24:44 至 14:25:06。只在隔离且无网络的调试容器采用[离线启动规则](diagnostic/prepare_rc.py)。省去 load-bpf-programs 触发，保留真实未加载状态，不启动 netd1shot 和 netd。该事件中的 Perfetto 内核设置也不执行。两个 Zygote 使用默认调度优先级。r2 Service::Restart 会启动已停止的服务，因此主 Zygote 重启钩子对 netd 使用 --only-if-running。原服务定义、关键服务失败逻辑及其他重启操作保留。

启动前用[独立调度探针](diagnostic/schedule_probe.py)将原事件和候选事件映射为隔离的目录标记，不执行真实加载器。两组都到达 Zygote 事件，只有原组触发 BPF 标记。原优先级 -20 在 exec 前被拒，按两份服务配置生成的 sleep 探针都以 nice 0 运行。复核两组信号、密钥业务拒绝及原容器限额。三份候选 RC 的摘要与实际挂载一致。

| 检查 | 结果 |
|---|---|
| 之前的等待 | 模块提交、earlyBootEnded、BootLevel(30) 和后续 1000000000 均得到确认。odsign 两个完成属性均为 1，验证结果为 0。没有观察到 BPF、netd 启动 |
| 主 Zygote | init 已拉起，SurfaceFlinger 申请 SYS_NICE 失败，其重启钩子要求重启运行中的主 Zygote。记录四次主 Zygote 收到 SIGKILL，不能由此判断主 Zygote 自身能否完成初始化 |
| 次 Zygote | 四个不同 PID 在 com_android_internal_os_Zygote.cpp 第 2335 行报告 Failed to unshare()。该处需要私有挂载命名空间。后续分叉路径也要求挂载隔离 |
| 最终退出 | lmkd 和 SurfaceFlinger 各有五次执行前设置能力失败。init 报告关键进程 lmkd 重复退出并进入 InitFatalReboot。无 OOM，容器退出码 0，验收脚本返回 1 |
| 开机与显示 | 八次状态变化采样均未观察到 system_server 或 sys.boot_completed=1。没有可用显示 |

复现时另建独立目录，沿用已验证的 init、libc、servicemanager、软件 KeyMint、APEX、vendor 日期覆盖与 metadata 子目录。用 `prepare_rc.py --offline-zygote` 从产品 system 目录生成五份 RC，运行 `vold-odsign-schedule` 对照并核对摘要。冷启动参数为 `--offline-zygote MAINTENANCE_DIR`，完整重试须另行确认。回退时撤下此次挂载或恢复第九次的独立目录及参数。两次实验均未启用特权模式、挂载宿主数据卷或更改宿主安全配置。

## 第十次后的四服务独立验证

2026-12-15，仍使用 r2 的原版可执行文件。每个目标单独运行在新的无网络、无 KVM、非特权容器中，使用只读根和 APEX、独立 binderfs 与空白临时数据。沿用已验证的离线维护、vold 和 odsign 前置检查。只触发目标服务及必需的准备动作，不触发完整开机。两份调试能力配置只用于这些独立容器，未写入冷启动脚本。

[服务探针](diagnostic/service_probe.sh)先比对挂载的 RC 和程序摘要。[进程观察器](diagnostic/observe_service.py)从容器 init 的新子进程核对可执行文件、容器 PID、UID、调度和能力集，再与 init 启动和退出记录对应。只看 init 拉起、退出码为 0 或重启后的进程名会误判。首轮按标签记录，第二轮按原进程 PID 记录所有标签，排除重启后的进程并保留 libpsi 和 libEGL 的首个错误。

| 原版服务 | 独立实验与结果 |
|---|---|
| lmkd | 两轮均以 UID 1069 执行，五组能力均为 0x22，仅 DAC_OVERRIDE、KILL。均因内存压力监控初始化失败退出，状态码为 0，验收返回 1。第二轮 libpsi 报 errno 13，源码对应打开 /proc/pressure/memory 的 O_WRONLY 请求，尚未执行阈值写入。文件存在，未确认具体拒绝策略 |
| SurfaceFlinger | 两轮均以 UID 1000 执行，五组能力均为零。SkiaGL 调用 eglGetDisplay，进程收到 SIGABRT，原重启规则仍生效。第二轮首条致命错误是 libEGL 找不到 OpenGL ES 实现。未取得有效显示 |
| 主 Zygote | 两轮 app_process64 均以 UID 0、nice 0 执行。首轮堆栈位于 maybePreloadGraphicsDriver，第二轮确认与 SurfaceFlinger 相同的 libEGL 致命错误。均收到 SIGABRT，尚未到达 forkSystemServer |
| 次 Zygote | 一轮 app_process32 以 UID 0、nice 0 执行。延迟预加载路径在 UnmountStorageOnInit 的 unshare(CLONE_NEWNS) 失败，随后收到 SIGSEGV。与第十次同一报错 |

两组 Zygote 的 derive_classpath 和 art_boot 均退出 0。三次按 PID 重采都未混入其他 PID。七次服务验收均返回 1，无 OOM，实验后容器和 binderfs 均已清理。未执行第十一次冷启动。

### 判读与复现

- r2 的 `system/memory/lmkd/libpsi/psi.cpp` 区分打开和写入失败。容器内 /proc/pressure/memory 显示 0666，cgroup v2 挂载只读。仅凭文件模式不能推断监控可用。原版延迟监控开关只推迟注册，开机后仍需真实压力监控。
- `frameworks/native/opengl/libs/EGL/Loader.cpp` 按属性和候选路径选择驱动。原镜像的 system 有 32 位和 64 位 ANGLE 库，未找到 vendor 的 EGL 驱动目录或 Vulkan 驱动。后续使用同版 SwiftShader 的结果见 [CPU 离屏绘图](#cpu-离屏绘图)。
- `frameworks/base/core/java/com/android/internal/os/ZygoteInit.java` 的图形预加载早于 initNativeState 和 forkSystemServer。`frameworks/base/core/jni/com_android_internal_os_Zygote.cpp` 在 2334 行为 Zygote 创建挂载命名空间，587 行与 1962 行附近还要求子进程拥有独立挂载视图，随后隔离应用数据及 JIT 目录。宿主 unshare(2) 说明单独使用 CLONE_NEWNS 需要 CAP_SYS_ADMIN，实测能力上限不含此项。没有改变宿主安全策略、授予该能力或省略应用隔离。原版错误未给出 errno，无法仅凭该日志断定哪一层先拒绝了调用。

使用上文的独立测试输入，`MODE` 每次仅选 `vold-isolate-lmkd`、`vold-isolate-surfaceflinger`、`vold-isolate-zygote` 或 `vold-isolate-zygote_secondary` 之一。出现已知失败时先检查结果，不能自动循环重试。

```bash
sudo bash "$scripts/test-keystore.sh" "$image" "$PRODUCT_OUT" "$fixture" "$MODE" "$stage"
```

核对同一前缀的 .inputs、.target-identity、.target、.target-state 和 init 日志。lmkd 另有 .pressure。只保留测试环境中的私有原始记录。撤下临时容器和挂载即回退。服务稳定存活后仍须单独验证功能，不能将进程存活记为开机通过。

## 图形预加载与内存监控对照

2026-12-15，在上述独立环境各做一次单项对照。每次从只读属性未设置的状态开始，设置后读回核实，再启动目标。目标可执行文件与服务 RC 摘要分别和上一轮一致。两个容器均未触发完整启动，未增加 SYS_ADMIN 或更改应用隔离。

| 独立模式 | 观测结果 | 验收边界 |
|---|---|---|
| `vold-isolate-zygote-no-gl-preload` | 只设 `ro.zygote.disable_gl_preload=true`。主 Zygote 记录 end preload，未再出现 libEGL 致命错误。进入 initNativeState 后在 Zygote.cpp:2335 的 unshare 失败，收到 SIGABRT | 图形预加载以外的下一处阻塞已定位，与次 Zygote 相同。服务验收仍返回 1。没有修复 OpenGL ES 或启动 system_server |
| `vold-isolate-lmkd-delay` | 只设 `ro.lmk.delay_monitors_until_boot=true`，确认无优先级更高的实验属性。UID 1069 的同一进程在约 8 秒和 10.3 秒时两次响应 LMK_GETKILLCNT，计数均为 0，无重启。五组能力仍为 0x22 | 开机前查询验收返回 0。未执行杀进程或压力测试，未验证开机后监控。写 sys.lmk.reportkills 被拒，锁内存、实时调度及部分线程提优仍有警告 |

锁定的 r2 中，ActivityManagerService.java 第 6428 至 6432 行在写入真实开机属性后调用 ProcessList.startPsiMonitoringAfterBoot。该方法发送 LMK_START_MONITORING，lmkd.cpp 第 1503 行附近仍会初始化压力监控，失败会退出。lmkd.rc 的 --boot_completed 另有内存事件初始化路径。仅看到开机属性瞬间变为 1 不足以证明服务稳定。AppExitInfoTracker.onSystemReady 将 sys.lmk.reportkills 复制到持久属性，用于报告低内存退出记录是否受支持。本轮保留写入拒绝，未补授权限。

### 复现两个对照

沿用上一节输入。只在 Linux x86_64 上从锁定源码根目录使用同版 `lmkd.h` 编译[只读客户端](diagnostic/lmkd_query.c)，保存到新的独立测试目录。主 Zygote 组无需这个客户端。模式单独选择，出现故障保留非零返回值。

```bash
test ! -e "$fixture/lmkd-query" &&
cc -std=c11 -O2 -Wall -Wextra -Werror -static -isystem system/memory/lmkd/include \
    "$scripts/diagnostic/lmkd_query.c" -o "$fixture/lmkd-query" &&
"$fixture/lmkd-query" --self-test
```

客户端只挂载在 lmkd 延迟组，以 UID/GID 1000 发送网络序三整数查询，参数均为 1001，按 r2 get_killcnt 读取总计。通过 SCM_CREDENTIALS 匹配每份回复的发送 PID 和 UID，防止将 init 创建的监听套接字误判为真实服务。自测核对请求字节、零及正计数、负值、错命令、长短包和截断。常规及 ASan/UBSan 版本的报文自测通过。实际容器使用静态客户端。原始回复、属性和身份记录只留在私有环境。销毁各自的临时容器即可撤销开关，完整启动配置未改变。

## Zygote 挂载隔离与 ReDroid 对照

2026-12-15。两条 Zygote 路径都已在 r2 的 `frameworks/base/core/jni/com_android_internal_os_Zygote.cpp` 第 2335 行失败。锁定的 frameworks/base 修订为 `008444ab4b0b846a884dcbe6de97d8d5cd4e7451`。第 2334 行创建独立挂载命名空间，随后设置单向挂载传播并清理继承的存储视图。即使没有外部存储，第 1965 行仍会通过第 587 行为新进程建立独立视图，再按需隔离应用数据、JIT 和存储目录。仅跳过初始化调用无法解决子进程隔离。

| 依据 | 能够确认的范围 |
|---|---|
| [ReDroid 官方 Docker 示例](https://github.com/remote-android/redroid-doc/blob/eba9a489990f3f558b7115f25fdc782d610ee8ad/README.md#L53-L58) | 示例使用 privileged。示例版本是 Android 12，不能据此认定 Android 17 作者使用相同参数，也不能推断完整特权是必要条件 |
| [Android 17 PR 8](https://github.com/remote-android/redroid-patches/pull/8) 的 [frameworks/base 补丁](https://github.com/RubenDiaz95/redroid-patches/blob/10f0afd331de1ebf367624ff2b62293c6ba453cf/android-17.0.0_r1/frameworks/base/0001-fix-booting-on-Android-17.patch) 和 [PR 7 的对应补丁](https://github.com/Nredroid/redroid-patches/blob/b24e3d8137c7f52c670c7097b3a10ed4c37bb46d/android17-release/frameworks/base/0001-ignore-cgroup-error.patch) | 两者都仅修改 ProcessList.java 对进程组创建错误的处理。检查两份 PR 的变更和缺失的大文件后，未发现对 Zygote 的 CLONE_NEWNS 或应用数据隔离函数打补丁。PR 8 报告的开机结果仅适用于作者的 r1 环境 |
| [PR 8 的 init 补丁](https://github.com/RubenDiaz95/redroid-patches/blob/10f0afd331de1ebf367624ff2b62293c6ba453cf/android-17.0.0_r1/system/core/0001-fix-booting.patch)和[配套产品](https://github.com/RubenDiaz95/device_redroid/blob/03d70f8cafc1864e70816d1fc3c92ee003072cef/redroid.mk) | init 使用 CLONE_NEWCGROUP，产品继承 emulated_storage.mk。前者隔离 cgroup 视图，不能为 Zygote 创建挂载视图 |

### 单次 Linux 实验

目标是验证在宿主普通用户没有有效能力的条件下，能否在单独的用户命名空间内使用 CAP_SYS_ADMIN 创建子挂载视图。[实验程序](diagnostic/mount_views.py)只针对 Linux 和 Python 3.12 以上，单独运行，未接入任何启动或构建流程。预期仅映射当前非 root 身份，在私有挂载树内启动两个进程，各自在同一路径上使用独立 tmpfs，放弃能力后同时核对标记。两个子进程必须各自只能看到自己的标记，父进程与宿主仍见空目录。保留共同 PID 命名空间以检查身份。此测试不覆盖 Android 多 UID 映射、Binder、应用级安全或进程不可见性。

单次实验在建立 UID 映射时返回 EPERM，unshare 退出 1。同一秒的内核审计显示 unshare 发生 userns_create 事件，随后 AppArmor 在 unprivileged_userns 配置下拒绝 sys_admin。没有进入两个测试进程或 tmpfs 挂载阶段。该拒绝只解释本次独立实验，原版 Zygote 日志未给出 errno，不能由此归因其全部失败。未调整宿主策略、未给 Docker 增权、未运行 Android。实验前后登录进程的能力与命名空间、挂载传播和用户命名空间限制值一致，无残留测试目录、进程或挂载。授权限一次，已停止。

### Docker 双 Zygote 验证

2026-12-15，在同一专用 Ubuntu 主机上改用 Docker 的独立挂载空间。只在临时容器额外授予 `SYS_ADMIN` 并设置 `apparmor=unconfined`，保留默认 seccomp、禁止提权、只读根目录、禁用网络、私有数据和独立 Binder 设备。未启用 privileged 或修改宿主策略。这一配置扩大了容器权限，仅供离线调试。本轮只验证两项组合，不推断其中某一项单独是否足够。

先用静态 Linux 探针模拟原版的 `unshare(CLONE_NEWNS)` 和递归 `MS_SLAVE`。两个同时存活的子进程分别在同一路径挂载 tmpfs，切换至 UID 10001 和 10002 后有效能力均为零，各自只能看到自己的标记。容器 PID 1、父进程和宿主仍见空目录。第一次宿主检查误把只读探针文件名识别为挂载源，收窄至 tmpfs 类型与精确源名后重测通过。两次均已清理。没有验证真实应用数据隔离。

仅在上述授权范围内，使用[独立服务脚本](test-keystore.sh)的 `vold-isolate-zygote-pair` 模式，输入同[图形预加载对照](#图形预加载与内存监控对照)。脚本在 Linux 主机用静态 C 运行库编译[只读客户端](diagnostic/zygote_query.c)。[双进程检查](diagnostic/zygote_pair.sh)先启动次进程，再启动带原版 `--start-system-server` 的主进程。沿用默认优先级与关闭 GL 预加载对照。通过 UID 1000 发送 r2 的 `--query-abi-list` 和 `--get-pid`。核对原程序摘要、首次 exec 的 PID、挂载空间和服务日志，持续性要求同一对 PID 至少间隔八秒仍可应答。检测到退出提前采集，重启替身不算通过。

| 独立实验 | 结果 |
|---|---|
| 首次连接 | init 已绑定套接字，次 Zygote 仍在加载 ART，客户端收到 ECONNREFUSED。改为在原进程存活期间限时等待监听，仅对连接被拒进行等待，不重发已提交的查询 |
| 首次双应答 | 次、主进程分别返回 x86、x86_64 和正确 PID，均进入接收命令阶段。主进程创建了 system_server 子进程。精简测试环境缺 /mnt/user，子进程在 Zygote.cpp 第 819 行准备 /mnt/user/0 时失败，随后主进程退出 |
| 补全用户存储 | 从 r2 init.rc 选取五条目录和两条默认挂载规则，沿用独占 tmpfs。确认 init 可见 /storage，两个 Zygote 均已卸下该挂载且与 init 分属三个不同的挂载空间。双接口再次应答。子进程越过存储准备，在第 2004 行因创建 /sys/fs/cgroup/system/uid_1000 返回 ENOENT 中止，主进程未通过持续性检查 |
| 接入真实 cgroup | 第四轮使用 `vold-isolate-zygote-pair-cgroup`。内核确认子进程进入本容器的 system/uid_1000/pid_773。原版 Zygote.cpp 第 2224 行调用 selinux_android_setcon 设置 system_server 固定标签失败，子进程中止，主进程退出 |
| 只读覆盖 64 位运行库 | 第五轮使用 `vold-isolate-zygote-pair-runtime`，北京时间 15:20:53 至 15:21:10。次、主进程分别返回 x86、x86_64 和 PID 747、788。子进程 810 进入真实 cgroup，命中调试条件，进入 SystemServer.run，设置主线程优先级时抛出异常。主进程退出，次进程仍能应答。八秒持续性验收失败，累计五轮后暂停 |

锁定的 `ZygoteInit.java` 在 `initNativeState` 和构造 ZygoteServer 之后才进入命令循环。主进程还要先调用 forkSystemServer。创建子进程只证明执行了 fork，不能证明 SystemServer 的 Java 入口已启动。r2 的 `system/core/libprocessgroup/task_profiles.cpp` 为系统 UID 选择 system 子树，`processgroup.cpp` 还需要真实的 cgroup.procs。现有 init 的 POSIX 进程组适配只覆盖 init 自身，无法替代 Zygote 子进程的调用。

#### cgroup v2 独立对照

在私有 cgroup 命名空间下，[校验脚本](diagnostic/cgroup_scope.sh)核对 Docker 分配的 systemd scope、内核委托、PID 和挂载身份。独立探针第一次直接挂载到已有根目录，收到 EBUSY。第二次[探针](diagnostic/cgroup_scope.c)在临时目录核对设备号和 inode，拒绝错误身份，只把实际的 system 子组挂到容器内的 `/sys/fs/cgroup/system`，随后卸下临时挂载。根层级仍为只读。子进程的宿主 cgroup 记录与 cgroup.procs 一致，父进程留在原组。外层内存 1 GiB 和进程数 256 的限制保持不变。删除容器后 scope 消失。

第四、五轮均由[宿主观察器](diagnostic/observe_service.py)核对原主进程、子进程在两层 PID 空间的身份及真实归属。第五轮采样在子进程降权前，未取得八秒后的 UID 和组成员记录。可选 memory 控制器启用仍有警告。

#### 离线调试版运行库

在锁定的 r2 源码根目录，用 `python3 -B "$scripts/diagnostic/build_zygote_runtime.py" "$debug_parent"` 复用已有构建图。[构建脚本](diagnostic/build_zygote_runtime.py)检查 Zygote.cpp 摘要，在临时目录应用[单点补丁](diagnostic/zygote_runtime.patch)，仅重编该 64 位对象并重链接 libandroid_runtime.so。首次严格应用因补丁上下文不匹配失败，修正上下文后构建耗时 15.25 秒，峰值 RSS 约 26 GiB。原版与调试版 SONAME、动态依赖和 1850 个导出符号一致，新增导入 getgid 由同版 bionic 提供。

只在本次临时容器中将产物从调试目录的 `runtime/libandroid_runtime.so` 只读挂载到 `/system/lib64/libandroid_runtime.so`。核实宿主无 selinuxfs，产品为 userdebug。限定 system_server 分支、系统 UID 和 GID、调试属性 `ro.cm17.offline_system_server=1`、ro.debuggable、Docker 环境标记及 `is_selinux_enabled() == 0`，只省略一次固定标签切换。其他路径保留原处理。提取条件做合成验证，1 个正例和 95 个反例通过。该环境没有 Android SELinux 域隔离。

核对实际进程映射的设备号、inode 和摘要，主进程使用调试库，次进程使用原版 32 位库，两者的 libselinux 均为原版。第五轮的同一子进程先记录调试分支，再执行到 `SystemServer.java:915`。第 959 行请求前台优先级，ART 在 `art/runtime/thread.cc:5148` 调用 setpriority 失败，随后 `Process.java:1606` 抛出 SecurityException，目标 nice 值为 -2。尚未到达第 962 行的主消息循环准备。后续崩溃上报失败发生在异常之后。

原版 `system/core/rootdir/init.rc:47` 设置 `setrlimit nice 40 40`，独立测试的精简规则只设置 nofile。主 Zygote 的能力集合不含 SYS_NICE。本轮未记录子进程实际 RLIMIT_NICE 或 setpriority 的 errno，限额原因待验证。签名验证仍失败，未验证显示、应用数据隔离或完整开机。

原来的单服务模式仍拒绝 SYS_ADMIN。移除临时容器即撤下所有覆盖，未改动宿主全局配置、原版 app_process、系统分区、冷启动脚本或原镜像。没有执行第十一次完整冷启动。

## 双 Zygote 与系统服务

2026-12-15，沿用[独立挂载与 cgroup](#docker-双-zygote-验证)、[调试版 64 位运行库](#离线调试版运行库)和同版 r2 产品。P5 后经确认继续。每轮创建新的无网络容器、私有 binderfs、独占临时数据和可写 cgroup 子树，不映射 KVM。保留只读根、默认 seccomp、禁止提权、1 GiB 内存和 256 个进程的外层限制。双 Zygote 实验仍使用 SYS_ADMIN 及容器级 `apparmor=unconfined`。当前没有 Android SELinux 域隔离，仅限离线调试。

下表的后缀接在 [test-keystore.sh](test-keystore.sh) 的 `vold-isolate-zygote-pair-` 后。沿用同一组输入，逐轮增加已验证的条件。每轮均保留首次 exec 身份，核对原 PID、启动时间、套接字应答和挂载空间。SystemServer 另核对子进程、UID、优先级和内核 cgroup 成员。八秒验收不要求系统完成开机。

| 轮次与模式后缀 | 改动 | 实测 |
|---|---|---|
| P6 `nice` | RLIMIT_NICE 设为 22 | 主线程达到 nice -2，开始初始化线程池。创建共享内存时找不到 ashmem，退出 |
| P7 `memfd` | 在两个 Zygote 启动前设置 `sys.use_memfd=true` | 越过共享内存创建，在注册 system_server_dumper 时被拒 |
| P8 `platform` | UID 1000 增加经确认的 284 个精确服务名 | 注册 system_server_dumper 成功。显示和动画线程分别无法设置 nice -3 和 -4 |
| P9 `android` | 按原版 init.rc 设置 40 | 首次通过双 Zygote 八秒检查。核对 ApplicationSharedMemory 的 memfd 映射。SystemServer 等待 apexservice |
| P10 `reader` | 增加只读 APEX 查询 | 再次通过。SystemServer 读到 40 个模块，完成 StartActivityManager，开始等待 SystemSuspend，Installer 同时重试 installd |
| P11 `power-install` | 增加两个原版服务和四个注册名 | 再次通过。StartPowerManager 耗时 3 毫秒，随后进入 StartDisplayManager，连续八次等待 SurfaceFlingerAIDL |

### 优先级和服务清单

[独立探针](diagnostic/nice_probe.c)在 UID 1000、无任何能力的容器内对照。默认 0 时请求 -2 返回 EACCES，22 时能到 -2，-3 返回 EACCES。40 时 -2、-3、-4、-20 均成功，最后恢复为 0。P9 起沿用 `system/core/rootdir/init.rc` 第 47 行的软硬限额 40，未增加 SYS_NICE。

[清单生成器](diagnostic/platform_services.py)核对 r2 的预编译策略、平台上下文、system_server.te 和分析工具。最初统计遗漏三项带前导空白的名称，重新解析后得到 287 项。只使用获批的 284 项，排除 `android.system.vmtethering.IVmTethering`、`ranging`、`supervision`。按字典序每行一个名称，以换行结束，SHA-256 为 `404e1c0a8366bdba8352b445539033e63ce6289337d503e4d906436e3a73277b`。两版管理器均通过 284 个正例、1988 个错误 UID 及 568 个近似名称测试。同 UID 的进程共享该注册范围。

### 只读 APEX 查询

[只读服务](diagnostic/apex_reader.cpp)复用 r2 生成的 AIDL 接口。[构建前](diagnostic/apex_reader.py)核对 40 个原始包、内部清单及预展开版本，逐项限定活动的出厂模块。模块 DER 摘要与软件 KeyMint 对照一致。运行时再次核对只读挂载和实际 manifest。仅 UID 1000 能查询 getActivePackages 和 getAllPackages。UID 0、1017 拿到句柄后两项查询均被拒，UID 2000、10000 拿不到句柄。三个取得句柄的身份分别通过 22 个拒绝检查。用实际子进程 PID 区分 SystemServer 和独立校验客户端的查询。未设置 apexd.status，未开放安装、更新或回滚。

### 电源和安装服务

北京时间 15:48:51 至 15:49:20，P11 首次实测通过。[临时配置](diagnostic/power_install.py)先锁定原版可执行文件和 RC 摘要，只提取两段服务声明，不触发其余动作。在空白 tmpfs 上按同版 init.rc 创建十个目录，仅复现属主和模式，不启用文件级加密。[独立检查](diagnostic/power_install.sh)确认启动前四个名称均不存在，启动后注册者为首次 exec 的进程。两次检查相隔约 13.44 秒，原 PID、启动时间及五组能力保持一致。

| 原版服务 | 注册范围 | 验证依据 |
|---|---|---|
| system_suspend | UID 1000 的 `suspend_control`、`suspend_control_internal`、`android.system.suspend.ISystemSuspend/default` | 移除 BLOCK_SUSPEND 后五组能力均为空。/sys 和两个电源节点只读。原版服务打开 wakeup_count 和 state 均返回 EROFS，未持有这两个文件，观察到两个稳定连接的匿名 Unix 流套接字，符合 r2 的虚拟设备分支。原程序尝试写入 pm_fs_abort 也被只读挂载阻止 |
| installd | UID 0 的 `installd` | 仅移除 DAC_READ_SEARCH，保留容器已有的 SYS_ADMIN 等八项。空白目录初始化后检测到用户 0 配置目录和原版写入的布局版本 3 |

四个名称在[旧策略](diagnostic/service_policy.h)的对照中均未启用，新策略通过[错误身份与相似名称测试](diagnostic/power_install_test.cpp)。两次跨进程检查均确认 UID 1000 的 ping 与精确描述符通过，UID 2000 无句柄。Binder 调用者 PID 证实 SystemServer 自身查找了 installd 和电源接口，Installer 未再重试。电源、温控、恢复和灯光服务已注册。未配置 ILights HAL 的警告未阻断启动。未请求宿主休眠，未测试应用安装。

### 复验与范围

使用同一份已验证的 r2 构建图，分别在新的调试目录运行以下操作。保留 P10 的管理器和所有已核对的输入，不替换原始产物。

1. 用 [rebuild.py](diagnostic/rebuild.py) 的 `--reuse-bootstrap` 参数指向同版调试目录。P8 至 P10 加 `--platform-services`，P11 另加 `--power-install`。仅重链接管理器，两版耗时分别为 9.33 和 9.22 秒。分别放入测试目录的 `platform/servicemanager` 和 `power-install/servicemanager`。
2. 用 [build_binder_aidl.py](diagnostic/build_binder_aidl.py) 的 `--apex-config` 指向已核验的预展开配置，将生成的 apex-reader、apex-info-list.xml、manifests.txt 放入 `reader/`。P11 另用 `--keystore` 构建只读探针，单独放入 `power-install/probe`，不替换旧探针。
3. 在独立调试模式下核对脚本和全部输入摘要，按表选用相应模式。移除容器即可撤下覆盖。P6 至 P11 均未发生 OOM，容器、binderfs 和私有 cgroup 均已回收。

P11 未启动 SurfaceFlinger。签名验证、开机后 PSI、网络、应用隔离、有效显示、完整开机及 ARM64 翻译仍未通过验收。未触发第十一次完整冷启动，未设置 `sys.boot_completed`。

## CPU 离屏绘图

2026-12-15 在锁定的 Android 17 QPR2 r2 x86_64 产品上，使用已有 Siso 构建图、离线模式及 8 路并行。只构建 64 位 vendor 中间目标，未重打分区。三轮构建前均检查了可用内存和数据盘。

| 目标 | 源码提交 | 耗时 | 成功步骤 |
|---|---|---:|---:|
| `vulkan.pastel` | external/swiftshader `f9352b434124feae657abb9bd59ff81223ece1ef` | 9 分 58 秒 | 1507 |
| `android.hardware.graphics.composer3-service.ranchu` | device/generic/goldfish `6d6774dfaa9afa24226c088e2a454e864b253c28` | 1 分 46 秒 | 1125 |
| `android.hardware.graphics.allocator-service.minigbm` 和 `mapper.minigbm` | external/minigbm `55d28e73f16e7c2dca149453f21629e74a32cd9e` | 17 秒 | 58 |

[绘图探针](diagnostic/render_probe.cpp)经 Android 自带 EGL、GLESv2 和 Vulkan 加载器，使用 ANGLE 和 SwiftShader CPU 设备。通过 GLES 着色器绘制两张 23×13 的非对称图案。[主机校验器](diagnostic/render_check.py)独立生成期望字节，核对原进程身份、六个库的映射和摘要、全部 598 个像素的 RGBA 通道。不给出预录图像，也不依赖宿主显卡。两帧 SHA-256 分别为 `fffa8b6447176c95514c815366128531471a1bed8ed1550ae4de7816f1933da2` 和 `2edd87838f9ee3f8d9f5496e203a43ee23b919ab0dd2134758f8b13e11a1be2e`。

| 独立实验 | 实测结果 |
|---|---|
| G1 | 复制时受 umask 影响，KeyMint 不能执行。保留模式差异并按前轮原权限重新复制 |
| G2 | 编译并行期间 Binder 审计少 41 项，原因未证实，未放宽断言 |
| G3 | 编译后原样重测，24 项元数据请求和 126 项拒绝匹配。无驱动时零设备、零像素的负对照通过 |
| G4 | 仅加入 vulkan.pastel 时，sphal 缺 vendor 版 libhardware.so，仍为零设备 |
| G5 | 加入同版 libhardware 后识别一个 CPU 设备。ANGLE 在 EGL 初始化时提前查询窗口格式，触发缺失的 GraphicBufferMapper |
| G6 | 仅关闭可选的无表面格式预查询，EGL 1.5 和两帧离屏读回通过 |
| G7 | 两帧再次通过。原版 SurfaceFlinger 首个进程进入 SkiaGL，在创建 HidlComposer 时找不到 hwcomposer，收到 SIGABRT。两个接口均未注册，init 的重启进程不计通过 |

G3 至 G7 对照见[绘图启动脚本](diagnostic/render.sh)。`ro.hardware.egl=angle`、`ro.hardware.vulkan=pastel` 只影响临时容器。G6 起另设 `debug.angle.feature_overrides_disabled=supportsSurfacelessQueryExtension`，对应 external/angle 的 DisplayVk.cpp 和 renderer_utils.cpp。未修改 ANGLE 源码。G1 至 G6 均没有启动 SurfaceFlinger。

## 合成器与图形缓冲区

[合成器检查](diagnostic/composer.sh)使用 Ranchu 的 `ro.vendor.hwcomposer.mode=noop` 和 `ro.vendor.hwcomposer.display_finder_mode=noop`。这个模式提供占位屏，`NoOpFrameComposer::presentDisplay` 不输出帧。VKMS 在 B2 中为 minigbm 提供缓冲区设备。屏幕参数取自 Ranchu 的 DisplayFinder.cpp，不能当作 VKMS 输出的证据。

Ranchu 的源码声明为 V6，r2 的 `assemble_vintf` 将未冻结的接口降为 V5。生成的 IComposer.h、硬件清单和两轮运行时结果一致，接口哈希为 `07c2ff93a65553c0f274ab0f688fd55f42402fac`。202604 系统兼容性矩阵接受 V4 至 V5。[查询客户端](diagnostic/composer_probe.cpp)通过真实的跨进程调用检查该版本、能力、连接回调、活动配置和错误返回。

| 独立实验 | 结果与边界 |
|---|---|
| H1 | 同一原版合成器相隔 8.12 秒两次应答。创建客户端时 ComposerResources 初始化触发 `gralloc-mapper is missing`，服务中止，客户端收到 DEAD_OBJECT。未启动 SurfaceFlinger |
| B1 | 容器仅有新增的 VKMS 节点。旧离屏探针拒绝任何 DRM 节点，提前返回 2。后续仅在显式 VKMS 模式核对唯一的设备名、字符设备号和 sysfs 归属。未启动分配器 |
| B2 | 16:43:08 至 16:43:39，原版 minigbm、Ranchu 和 SurfaceFlinger 依次通过独立服务检查。未启动 Zygote 或 SystemServer，未执行完整冷启动 |

B2 的分项证据如下。

- [缓冲区探针](diagnostic/buffer_probe.cpp)先 fork，再经 AHardwareBuffer 分配 37×19 的 RGBA8888 缓冲区，实际步长 64 像素。父进程写入，子进程经 Unix 套接字导入、逐通道读回并改写，父进程再次读回。[记录校验](diagnostic/buffer_check.py)确认两进程映射相同 Mapper 5 文件，四次操作的缓冲区 ID 和步长一致。零层描述和无效套接字被拒绝。
- 同一合成器间隔 8.12 秒两次响应查询，创建客户端并收到屏幕 0 连接回调。活动配置 0、720×1280、双轴 320 dpi、周期 33,333,333 ns。无效屏幕和配置分别返回 BAD_DISPLAY、BAD_CONFIG。客户端退出后才启动 SurfaceFlinger。
- 原版 SurfaceFlinger 首个 PID 的观察窗口为 8.18 秒，未重启。实际加载 SwiftShader 和 AIDL 合成器。`SurfaceFlinger`、`SurfaceFlingerAIDL` 的发布进程、ping 和接口描述符均通过，`dumpsys SurfaceFlinger --display-id` 返回 `EMU_display_0`。此前独立验收三次失败，本轮首次通过。时长从进程启动后开始计算，未测试长时间运行。
- 屏幕上电仍返回 `NO_RESOURCES`。Ranchu 的 Display.cpp 在当前产品上尝试连接模拟器宿主，日志确认连接失败。DrmClient.cpp 的默认设备选择还要求 virtio，不能仅凭切换属性推断可用 VKMS 输出。另有密度属性缺失、调度优先级设置失败、一次 384×384 RGBA_FP16 分配失败。该格式不在本次 VKMS 后端支持列表内，与 Skia Cache.cpp 可跳过的纹理预热路径相符。这些错误在观察窗口内没有终止服务。
- B2 只验证独立图形服务。后续的[联合实验](#系统服务与图形联合验证)分别记录 SystemServer 显示初始化进度和实际截图。仍未验证真实画面、开机动画、32 位图形栈或完整开机。

### 复核与回退

1. 仅使用同版独立调试目录。以 Siso 原始链接响应文件为依赖依据，保留原始分区和 Docker 镜像。将驱动、同版 vendor 的 libhardware.so 及 [独立客户端构建器](diagnostic/build_binder_aidl.py) 的 `--render` 产物存入 `render/`。前者的 SHA-256 为 `2fe901e9a4d201aae090ef90ba2c260f296f6102882eb6a592380039f767cd98`。
2. [合成器输入](diagnostic/composer_inputs.py)核对原版 HAL、配置和依赖，补齐 28 个缺失的 vendor 库。[分配器输入](diagnostic/minigbm_inputs.py)补充 minigbm、Mapper 5、四个依赖库及两个 VINTF 片段。两者在 AOSP 根目录执行，参数为测试目录。已有同名库必须一致。所有文件均只读挂载。
3. [管理器重建](diagnostic/rebuild.py)配合 `--reuse-bootstrap`，H1 用 `--composer`，B2 用 `--composer --minigbm`。将管理器和 `--composer` 客户端分别置于 `composer/`、`minigbm/`，另将 `--buffer` 客户端置于 `minigbm/`。[调试策略](diagnostic/service_policy.h)只为 UID 1000 增加 `android.hardware.graphics.composer3.IComposer/default` 和 `android.hardware.graphics.allocator.IAllocator/default`，同 UID 进程共享这两个注册权限。未启用 P11 平台服务清单。UID 2000 的查询被拒，三组策略通过 Linux ASan/UBSan 正反例。
4. [独立服务脚本](test-keystore.sh)沿用已核实的镜像 ID、产品目录、调试目录和维护目录。H1 模式为 `vold-isolate-surfaceflinger-hwc`。B2 的 `vold-isolate-surfaceflinger-vkms` 涉及宿主模块，仅在明确授权的专用主机上使用。[设备脚本](diagnostic/minigbm.sh)拒绝复用已加载的 VKMS，仅映射本次新增节点，限定容器内独立节点的属组。三个服务均使用 UID 1000、GID 1003、空能力，保留默认 AppArmor、seccomp、只读根和无网络环境。
5. 先销毁容器，再检查引用计数，只卸载本次加载且空闲的 VKMS。B1、B2 均已恢复原始 DRM 节点清单，没有宿主显卡映射、遗留实验容器、binderfs、临时 cgroup 或 OOM。四分区、原版图形输入和镜像 ID 已复核。回退时继续使用原镜像，不挂载调试文件。

## 系统服务与图形联合验证

2026-12-15 北京时间。在同一台专用主机和同一 r2 四分区镜像上，组合 P11 和 B2 已验证的服务。每轮使用空白 tmpfs、独立 Binder 设备和临时 VKMS，禁用网络。只在当前测试容器挂载核验过的文件。沿用 P11 的进程分组，J1 至 J8 的能力与 P11 一致。保留原版 SystemServer、SurfaceFlinger 和主次 Zygote 程序。主 Zygote 仍加载已说明的调试运行库。以下 J 编号只计联合实验。

| 轮次 | 本轮变化 | 实测结果 |
|---|---|---|
| J1 | 在 P11 中加入 B2，记录服务注册和查询 PID | 通过显示阶段。StartDisplayManager 5 ms，WaitForDisplay 8 ms，原始进程持续应答 8.097 秒 |
| J2 | 增加截图及备用分区预优化观测 | 显示 4 ms、7 ms，持续 8.096 秒。原版 screencap 返回全黑图。包管理器在等备用分区的预优化结果 |
| J3 | 临时关闭从不存在的备用分区复制预优化产物 | 扫描 173 个系统包，包管理器 788 ms 完成。BatteryService 因缺 IHealth 退出 |
| J4 | 增量构建原版示例 Health，增加 VINTF 和两项精确注册名 | 声明及注册成功，UID 2000 查询被拒。HealthLoop 等待 BPF，无应答。六秒超时，返回 124，在启动双 Zygote 前结束 |
| J5 | 仅离线 Health 跳过 BPF 等待 | 真实回调通过，BatteryService 1 ms、UsageService 2 ms。SettingsProvider 因用户 0 目录缺失无法打开数据库，SystemServer 退出 |
| J6 | 增加用户 0 父目录和同一 tmpfs 内的绑定 | InstallSystemProviders 160 ms，进入 DropBoxManager。HintManagerService 构造时读取空的 SupportInfo，SystemServer 退出 |
| J7 | 增加 r2 原版示例 Power HAL | IPower V7 的 getSupportInfo 成功。StartHintManager 1 ms，performance_hint 和 role 已注册。SupervisionService 在发布服务时收到 SecurityException |
| J8 | 保留原 284 个平台服务名称，给 UID 1000 单独补 supervision | 已发布 supervision，随后启动振动、多感官、动态系统及闹钟服务。原版 EventHub 因缺少 BLOCK_SUSPEND 中止 |
| J9 | 仅本轮额外授予 BLOCK_SUSPEND | StartInputManagerService 4 ms，input、device_state、window 均注册。SetWindowManagerService 期间 ProtoLog 拒绝配置文件，SystemServer 退出。查询 input 时服务已消失 |
| J10 | 独立镜像中只还原 core.protolog.pb 的符号链接，沿用 J9 权限 | ProtoLog 注册成功，窗口和输入联动通过，InputReader 识别虚拟设备。AdvancedProtectionService 因开关查询失败退出 |
| J11 | J10 独立镜像中用原版 aconfigd-system 做一次平台初始化 | 24 份开关表文件比对通过，原始 SystemServer 通过高级保护、以旧换新及输入法服务。持续性检查 8.095 秒，脚本返回 0。进入首次软件包优化，等待 artd，截图仍全黑 |
| J12 | 原版 artd 仅去掉 DAC_READ_SEARCH，允许 UID 1082 发布 artd | 114 个包有结果，4,003 ms 后进入后续阶段。176 次产物路径错误使严格检查返回 1。SystemServer 等待 netd |
| J13 | 在 J12 配置中增加独立验证过的离线 INetd 监听 | 原始 SystemServer 发布 network_management 并越过网络评分。加载网络统计库时 SIGABRT，主 Zygote 重启。返回 1，未取得新截图 |
| J14 | 在 J13 的只读 init 目录中仅补入原版 netbpfload.rc 首行 | API 37.2 读取及网络统计库映射通过。原始 SystemServer 在 CLAT 校验时 SIGABRT，未发布 netstats。返回 1，未取得新截图 |
| J15 | 在 J14 的临时 APEX 副本中替换 64 位 libservice-connectivity.so | 保留 47 条 CLAT 诊断并注册 11 个不可用入口，越过 JNI 初始化。BpfNetMaps 打开配置表报 ENOENT。未发布 netstats，主 Zygote 重启，返回 1，无新截图 |

J1、J2 和 J11 仅通过各轮的阶段检查。J3、J5 至 J10 均在首个 SystemServer 进程退出后返回 1。J4 没有启动双 Zygote。各轮均无 OOM 和 PID 上限触发，容器、binderfs、临时 cgroup 和 VKMS 已回收，原有 DRM 节点恢复一致。完整冷启动累计仍为十次。

### 结果判定与边界

- [联合流程](diagnostic/service_probe.sh)和[时序判定](diagnostic/joint_display.py)核对初次 fork 的 SystemServer 主线程、原始服务进程、Binder 调用者、下一阶段事件及持续应答。J3 的 BatteryService 抛异常后也记录了完成耗时。因此单条耗时记录不能作为成功证据。任一原进程退出或更换，整轮验收仍失败。
- J2、J11、J12 原版 screencap 读回 3,686,416 字节，四个头字段为 720、1280、1、1。921,600 个像素都是不透明黑色。SHA-256 为 `93b19478cff39f5f71d268307407f0c208ae158fd781bfd6c4bd286686ce2b11`。无输出合成器、上电错误、密度属性等问题仍在。应另用可辨识的真实图层对照截图，不能据此判定桌面或串流可用。
- J2 两次观察到 `sys.cppreopt=requested`，没有对应服务或备用分区。r2 的 DexOptHelper.java 第 138 至 163 行最多等待 100 秒。J3 起只读覆盖 system/build.prop 中的 `ro.cp_system_other_odex=0`，检查 `sys.cppreopt` 为空，不合成完成信号。
- [Health 输入](diagnostic/health_inputs.py)包含原版 AIDL V5 服务、两份缺少的 vendor 库和只读声明。只启动默认实例，去掉 WAKE_ALARM 和 BLOCK_SUSPEND，未导入 charger。UID 1000 增加 `android.hardware.health.IHealth/default` 和 `batteryproperties`，其中后者对应 system_server.te 的单独授权。原清单已有 battery。
- r2 的 HealthLoop.cpp 第 195 行通过 WaitForProgsLoaded.h 无限等待。J5 起[仅重编这个对象](diagnostic/build_health.py)并在独立目录重链接调试服务。只在 UID/GID 1000、调试容器、离线标记生效且加载属性为空时跳过该等待。原有 AttachFilter 仍尝试并报告缺失，唤醒定时器创建失败。未加载 BPF，未启动 netd。[查询客户端](diagnostic/health_probe.cpp)核对远程实例、版本和哈希、读取、注册回调、更新回调与注销。实测无电池，未伪造电量。
- J6 起按 FsCrypt.cpp、Utils.cpp、vold_prepare_subdirs.cpp 和 init 的实现，在[临时数据区](diagnostic/user_zero.py)创建 14 个基础目录和 40 个已核验模块的三组父目录。只允许 `/data/data` 绑定至 `/data/user/0`，校验挂载设备、来源和 inode。未调用 init_user0 的密钥或 zRAM 流程。应用和数据库由原版服务自行创建。J5 的 132 条应用数据准备失败，在 J6、J7 中变为各 132 条 restorecon 失败。installd 读取文件标签时报告无数据。应用数据、SELinux 域隔离、文件加密和持久性均未验收。
- J7 [原版 Power HAL](diagnostic/power_hal_inputs.py)沿用 nobody 和 system 组，能力全空。仅给 UID 9999 增加 `android.hardware.power.IPower/default` 注册名。[客户端](diagnostic/power_hal_probe.cpp)验证 V7 远程接口，示例实现不提供会话及 CPU、GPU 余量信息。与 P11 的 system_suspend 分开验证。没有调用宿主电源管理接口。
- J8 的补项来源于 r2 策略中有行首空格的声明。原 284 项清单不变，仍拒绝 `ranging` 和 `android.system.vmtethering.IVmTethering`。J8 与 J9 之间没有重编管理器、Zygote 或输入库。
- J8 的 EventHub.cpp 第 1022 至 1042 行检查进程有效能力。ZygoteInit.java 在 forkSystemServer 时取所需能力与当前有效能力的交集。J9 的主 Zygote 有效能力为 `00000010a02405fb`，其直接子进程 UID 1000 有效能力为 `0000001000000420`。相对 J8 容器只增加第 36 位，未增加第 35 位 WAKE_ALARM。子进程的能力上限已清空。核对原进程、父进程及启动时间，保持 NoNewPrivs、只读 /sys，不映射 /dev/input 和 /dev/uinput。此能力可能阻止宿主休眠，仅适用于明确授权的临时容器。
- r2 的 SystemServer.java 分开执行 StartInputManagerService 和 StartInputManager。前者构造并发布服务，后者在设置窗口管理器后才启动实际输入处理。J9 的两个阶段之间发生异常，不能据此认定输入线程、事件投递或触控通过。
- J9 复核发现[原打包逻辑](link_metadata.py)把普通文件改为硬链接后，虽然保留了内容和 inode，却改变了 ProtoLog 依赖的路径解析行为。原版 ProtoLogConfigurationServiceImpl.java 第 157 至 162、267 至 268、618 至 631 行只接受规范路径在 /system/etc/ 或 /system_ext/etc/ 下且后缀为 .protolog.pb 的文件。J9 的 `/etc/core.protolog.pb` 为硬链接，规范路径仍在 /etc 下。不能把旧版全部 4,569 路径导出比对成功当作 Framework 运行兼容的证据。
- J10 针对 J9 归档使用[独立修订脚本](diagnostic/protolog.py)。在受信任的旧归档和新文件路径上运行 `python3 diagnostic/protolog.py ORIGINAL.tar CANDIDATE.tar`，然后对副本执行原有 [import.sh](import.sh) 校验。全归档 2,036,889,600 字节，差分仅限 `/etc/core.protolog.pb` 的 512 字节头，链接目标为 `/system/etc/core.protolog.pb`。Docker 导出比对 4,569 条路径通过。保留 cgroups.json 和 task_profiles.json 的硬链接及原版信任校验，未修改默认打包器。容器内两个路径内容一致，113,535 字节，SHA-256 为 `ba5e1514d425f69f5bf0759a3d1a3e92cca196548c8b1f1836c0586b23930de7`。
- J10 的原始 SystemServer 在 SetWindowManagerService 中收到 49 组 ProtoLog 注册成功回执。输入客户端预先就绪并在发布后立即查询，service check 找到 input，dumpsys 返回原始 PID。StartInputManager 1 ms，InputReader 发现虚拟键盘和方向键。未连接宿主输入，未执行按键或触摸事件投递，未验证跟踪文件解析。
- J10 的主 Zygote 记录四次平台开关存储映射失败。SystemServer 共记录 190 次 android.permission.flags 和一次 android.security 包查找失败。AdvancedProtectionConfigLoader.java 第 134 行在查不到值时抛异常。本机同版 aconfig 工具读取 system/etc/aconfig_flags.pb，确认 `android.security.aapm_feature_disable_insecure_wifi_autojoin` 存在且为启用、只读。缺失的是运行时可读取的开关表。
- J11 仅在一次性 /metadata 上执行[原版平台初始化](diagnostic/aconfig.py)。从 aconfigd.rc 选择 platform-init 服务和 post-fs 中的四条 mkdir 及 exec_start，随离线 init 动作执行。未触发完整 post-fs，也未启用 early-platform-init、socket、Mainline 配置服务或在线覆盖。原进程 UID/GID 1000 在两路 Zygote 启动前以 0 退出，耗时 7 ms。四分区各两份映射表和两组值、信息文件与原版逐字节一致。只读映射证据覆盖 system 和 system_ext，未声称进程持续映射其余两组。主 Zygote 的平台映射失败从 4 次降至 0，SystemServer 的包查找错误从 191 次降至 0。
- J11 同一 SystemServer 在 1 ms 内完成 StartAdvancedProtectionService，发布 advanced_protection 及 tradeinmode。原始 PID 的 input、window 和 advanced_protection 在观察结束时仍可查询。内存峰值 441,667,584 字节，PID 峰值 194。仍有 132 条应用数据 restorecon 失败。屏幕截图与 J2 逐字节一致，尚未取得可辨识的画面。

### 首次软件包优化

J11 的主线程最后进入 SystemServer.java 第 2040 行 UpdatePackagesIfNeeded。ArtService 计划优化 114 个包。观察结束前没有完成证据。另有 storaged 缺失重试，StorageManagerService 启动耗时 3,002 ms。

同轮内由服务管理器自动请求启动 artd 七次。每次 init 都报告设置能力失败，七个子进程均以 6 退出。ART APEX 的 etc/init.rc 要求 DAC_OVERRIDE、DAC_READ_SEARCH、FOWNER、CHOWN，其中第 2 位 DAC_READ_SEARCH 不在本次容器上限内。失败发生在实际服务注册之前。原版 artd 使用 UID 1082，本次调试策略也未给这个 UID 注册 artd 的权限。这项潜在的后续问题来自源码核对，未实测注册拒绝。未给容器增加权限，未启动额外实验，未跳过优化。

第一次独立实验把单个 RC 文件挂到 APEX 内，触发 keystore2 的嵌套挂载拒绝，未运行 artd。第二次用[独立只读 APEX 副本](diagnostic/artd.sh)，逐文件核对仅普通 artd 的一项能力变化，保留预重启和 chroot 服务原样。原版 artd 由 init 启动，UID/GID 1082，五组能力均为 `0xb`。[远程客户端](diagnostic/artd_probe.cpp)两次调用 isAlive 成功，服务归属与初次启动 PID 一致。

J12 的原始 SystemServer 连续观察 11.439 秒，真实调用 artd。114 个包产生 115 条文件和 ABI 结果，其中 WebView 有两个 ABI。25 条 PERFORMED 都使用 verify，25 次 dex2oat 返回 0，共产生 2,822,632 字节。其余 90 条为 SKIPPED，没有 FAILED 或 CANCELLED。随后 UpdateMetricsIfNeeded 和 PerformFstrimIfNeeded 均结束。仍有 131 条应用数据 restorecon 失败以及 storaged 重试。

[严格验收](diagnostic/artd.py)仍失败。89 个路径共出现 176 次找不到挂载项的错误。r2 的 art/artd/artd.cc 第 1766 至 1794 行过滤 overlay，libarttools/tools.cc 从 /proc/mounts 查询，容器根使用 overlayfs。ART 的 Utils.java 第 290 至 300 行捕获异常后回退到 dalvik-cache。另见两次 boot.art 读屏障不匹配及 25 次 /mnt/expand 缺失。重放同轮三份记录均能分别报告包数和路径错误，未降低判定标准。

### 离线网络事件监听

J12 主线程进入 StartNetworkManagementService 后记录十次空 INetd。r2 的 NetworkManagementService.java 第 265 至 276、408 至 415 行在创建期间获取 netd 并登记监听。NetdService.java 第 75 至 114 行的无参查询使用无限等待。原版 netd 依赖当前离线环境没有的 BPF 和网络能力。

[监听探针](diagnostic/netd_listener.cpp)只实现登记。第一次构建误将描述符当作静态函数，第二次借用服务管理器编译参数与原版隐式 sp 构造不兼容。第三次从 r2 的 netd 构建规则获取 LTO 和 CFI 参数，[复用原版 EventReporter.o](diagnostic/build_binder_aidl.py)和版本 18 的 INetd。过滤真实网络控制器和后端。未改原版源码或产品对象。

独立模式 `netd-listener` 在只读根、无网络、1 GiB、256 PID 的容器中验证。UID 0 发布 netd，服务进程五组能力均为空。UID 0 和 1017 登记收到 EX_SECURITY，2000 和 10000 查不到句柄。UID 1000 核实 ping、描述符、版本及哈希，空监听被拒。109 个其他业务事务均成功传输并返回 EX_UNSUPPORTED_OPERATION，包含真实 interfaceGetList 调用。首次登记后持续观察 8.14 秒，同一回调再次登记在原版表中生成第二项。客户端退出后两项均被死亡通知移除。未生成网络事件，未提供实际联网。

### J13 的网络统计库中止

J13 仅执行一次。原始 SystemServer 以 UID 1000 查询 UID 0 发布的 netd，向原版 EventReporter 登记了一个回调，并用已有的权限发布 network_management。主线程依次完成网络管理、字体、文本服务、文本分类和网络评分，随后进入 StartNetworkStatsService。该进程收到 SIGABRT，监听表自动归零，主 Zygote 被杀后由 init 重新启动。未通过持续性验收。峰值内存 356,200,448 字节，PID 峰值 228。未触发 OOM 或 PID 上限。

- r2 的 NetworkStatsServiceInitializer.java 第 41 行加载 service-connectivity，该库依赖 libnetworkstats.so。崩溃记录与未剥离符号库的 Build ID 均为 `b642fb18c3cc4e6832fe4cfe6033472b`。地址 `0x1c8a2` 对应 Connectivity/bpf/headers/include/bpf/BpfUtils.h 第 121 行。反汇编确认是 fopen 返回空指针后的 abort 分支。
- 初始化函数在加载时从 `/system/etc/init/netbpfload.rc` 首行读取季度版本。原产品文件与源码相同，标明 2026 年第四季度、API 37.2。J13 挂载的精简 init 目录未包含该文件。此次尚未执行网络统计服务的 BPF 操作。
- J13 的首次软件包阶段耗时 4,035 ms。最后一次轮询仅捕获 111 条结果。保留原失败，分别重放最终进程日志、连续记录及网络观察记录，三者均为 114 个包、115 条结果，25 条 PERFORMED 和 90 条 SKIPPED。89 个路径共出现 178 次定位错误。仍有 132 条应用数据 restorecon 失败，无 Android SELinux 域隔离。轮询与末次采样的双重检查在 J13 记录上重放，J14 首次实测。

### J14 的版本恢复与 CLAT 校验

J14 仅执行一次，返回 1。原始 SystemServer 已越过 J13 的版本读取故障，在网络统计初始化期间加载另一个库时中止。未重新编译 AOSP 或原生组件，未修改 CLAT、服务权限或 BPF 属性。

1. [版本提取](diagnostic/netbpf_version.py)核对 r2 原版文件的 3,072 字节及 SHA-256 `ff0c6871ab0a2e89eab60c56ba691d19cd5b3897a1bfcbd5bed219ef4550aaa7`。保留首行和原换行，合计 60 字节，摘要 `b88b365b812ae8ffb647fabaafe3e16ecb7b7c7526a245f1e10d7a1498d8f23c`。去掉临时目录差异后，J13 的 20 项监听、管理器和 init 输入全部相同，J14 只新增这一项。未引入加载动作、等待条件或服务定义。
2. [容器检查](diagnostic/netd_listener.sh)以 UID 1000 从只读 init 挂载读回，内容逐字节相同，系统属性为 37.2。[原进程观察](diagnostic/zygote_pair.sh)核对了预展开 APEX 中原版 libnetworkstats.so 的映射、inode 和摘要。监听登记、network_management 发布及网络评分完成。前后两次读取的 `bpf.progs_loaded`、`init.svc.bpfloader`、`init.svc.netd1shot`、`init.svc.netd` 和 `sys.boot_completed` 均为空。
3. StartNetworkStatsService 已进入。libservice-connectivity.so 的实际 Build ID 与未剥离库均为 `d847b5598182ef6bf38e744a4229568b`。地址 `0xbb97` 对应 Connectivity/service/jni/com_android_server_connectivity_ClatCoordinator.cpp 第 136 行的 `verifyClatPerms()`，由第 582 行注册函数和 onload.cpp 第 44 行调用。47 条校验错误涉及预展开的 for-system 目录和 clatd 的属主、组、模式及 SELinux 标签，以及缺失的 BPF net_shared 目录、三个程序和两个映射。
4. 原始进程收到 SIGABRT，监听归零，主 Zygote 重启。未见 netstats 注册、统计服务完成或进入 StartNetworkPolicyManagerService。未把重启后的进程计为通过。峰值内存 345,944,064 字节，PID 峰值 226，未触发 OOM 或 PID 上限。临时容器、binderfs、cgroup 和 VKMS 均已回收。

**ART 单独验收失败。** UpdatePackagesIfNeeded 耗时 3,735 ms，轮询只取得 112 条结果，缺少结束事件。最终进程日志、连续记录及网络观察记录分别重放，均有 114 个包、115 条结果。24 条 PERFORMED 使用 verify，90 条 SKIPPED，另有 1 条 FAILED。89 个路径共 178 次定位错误。后续阶段仍推进到网络统计。另有 132 条 restorecon 失败，odsign 签名验证未通过。

J13 中完成优化的 `com.android.adservices.api` 在 J14 报打开 `/system/framework/x86_64/boot-framework-appsearch.oat` 失败。r2 的 art/artd/artd.cc 第 2444 至 2446 行与 art/libartbase/base/file_utils.cc 第 1012 至 1021 行对 ENOENT 使用 -1 占位。产品目录中没有该文件，但日志缺少实际 errno，尚不能据此确定失败原因，也没有证据表明它与版本注释有关。

ReDroid 的 [PR #8 对应补丁](https://github.com/RubenDiaz95/redroid-patches/blob/10f0afd331de1ebf367624ff2b62293c6ba453cf/android-17.0.0_r1/packages/modules/Connectivity/0001-fix-booting.patch)和 [PR #7 对应补丁](https://github.com/Nredroid/redroid-patches/blob/b24e3d8137c7f52c670c7097b3a10ed4c37bb46d/android17-release/packages/modules/Connectivity/0004-fix-bpf-loader-crashed.patch)均在中止判断前直接清除 fatal。J14 保留原版行为。

### J15 的离线 CLAT 与网络统计

J15 仅执行一次，返回 1。**CLAT 的中止点已越过，网络统计服务未创建成功。** 沿用 J14 的离线网络、容器权限和资源限制。原有 21 项监听、管理器及 init 输入逐项相同。保留原版 37.2 注释和 artd 的既有 RC 变化。只在同一只读 APEX 副本中另换一个库。

- [增量构建](diagnostic/build_clat.py)核对 r2 源文件、对象、未剥离库及响应文件，在独立目录重编 ClatCoordinator.cpp。链接响应文件的 28 项输入只换了一个对象。两次构建均通过，第二次使用整理格式后的头文件。最终库与原版的动态依赖、SONAME 和导出符号相同。构建产物 Build ID 为 `17cdcd978d56cfbe72ed8c79cc92ca3c`，SHA-256 为 `d0a1959d8a6964cd89bc67794f0ad53029ab6afa786ba954ed5fcbc5600625fe`。
- [调试条件](diagnostic/clat_offline.h)要求 UID 和 GID 均为 1000、存在 Docker 标记、可调试和专用离线属性均为 1、BPF 加载属性为空。保留原版权限、文件标签和 BPF 校验及其错误标记。只有条件同时成立时，CLAT 校验错误才不会触发进程中止。此时 11 个 JNI 方法保留原名及签名，调用时抛出 IOException，不执行原生操作。其他 JNI 注册步骤及其错误处理保持原样。
- [主机原生测试](diagnostic/clat_offline_test.cpp)使用 ASan 和 UBSan，覆盖 64 组条件组合、属性异常及 11 次模拟 JNI 调用。容器中验证了[注册事件](diagnostic/clat.py)，没有逐个发起真实 CLAT 操作。前后仅见 lo，未观察到 clatd。BPF、原版 netd 和开机完成属性均为空。未提供联网功能。
- 原始 SystemServer 登记离线监听并发布 network_management。进入 StartNetworkStatsService 后，保留了与 J14 相同数量的 47 条错误，并在 JNI 注册成功后报告 CLAT 不可用。随后执行到 NetworkStatsService.create。此轮加载器记录、专用日志和挂载文件摘要都已取得，但读取原进程映射时该进程已退出。两份动态库的实际映射、inode 和摘要核验仍失败。监听从登记到归零仅 52 ms。实验后把[观察器](diagnostic/netd_listener.sh)提前到网络管理服务注册之前启动，[原进程、分段记录与进程退出用例](../test_clat.py)仅经主机测试。
- r2 的 NetworkStatsFactory.java 第 135、202 行构造 BpfNetMaps。BpfNetMaps.java 第 615、477、368 至 371 行经 SingleWriterBpfMap 打开 `/sys/fs/bpf/netd_shared/map_netd_configuration_map`，nativeBpfFdGet 返回 ENOENT，构造函数抛出 IllegalStateException。日志中 6 ms 的阶段耗时出现在异常之后。未发布 netstats，未进入 StartNetworkPolicyManagerService。原进程退出，主 Zygote 重启。即使采样时间超过八秒，持续性检查仍失败。
- ART 阶段耗时 3,984 ms。轮询仅取得 110 条结果。三份末次或连续采样均为计划 114 个包、可见 113 个包、114 条文件和 ABI 结果，25 条 PERFORMED、89 条 SKIPPED。J14 失败的 com.android.adservices.api 本次执行成功。缺少 com.android.certinstaller 结果，不能推断其执行状态。保留 89 个路径的 178 次定位错误、132 条 restorecon 失败及 odsign 验证失败。
- 峰值内存 356,364,288 字节，PID 峰值 228，未触发 OOM 或 PID 上限。容器、binderfs、cgroup 和 VKMS 均已回收。四个分区、两份镜像、原生输入和历史记录复验通过。未执行新的完整冷启动。

BpfNetMaps.initBpfMaps 还会依次初始化多张表。r2 在 Connectivity/staticlibs/testutils 中提供实现 IBpfMap 的 TestBpfMap，只在进程内保存测试值。内存表无法执行内核规则或提供真实流量统计。J15 没有引入该替代实现。

### J16 的离线内存表

2026-12-15 在断网构建容器中复用 r2 的 TestBpfMap，独立验证 BpfNetMaps 的初始化、重复构造、表共享与故障传播。**以下结果仅覆盖主机测试及诊断 JAR 的构建。** 统计服务发布、存活时间、ART 和显示须用联合实验分别判定。

- [构建脚本](diagnostic/build_offline_maps.py)校验 8 个源码输入和原版服务 JAR，限定四份服务端文件，在独立目录重放 9 条本地构建动作。原版 JAR 与迁移包逐字节一致。对照原版，诊断 JAR 条目和非 DEX 内容一致，DEX 中 BpfNetMaps、ClatCoordinator、NetworkStatsService 和 BpfInterfaceMapHelper 分别有 11、1、6、1 处工厂调用。框架客户端、CLAT 数据面映射、原生统计和 tracing 调用保持原样。
- [工厂](diagnostic/OfflineMaps.java)按名称共享同一类加载器内的表，检查键值类型一致性。[运行条件](diagnostic/OfflineMapRuntime.java)要求 UID 1000、userdebug、Docker 标记存在且无 netd_shared 目录。必须配合断网容器和单独的只读 APEX 副本使用。内存表不保留内核只读文件描述符语义，缺失键的迭代行为也有差异。
- 主机 JVM 使用原版初始化逻辑、测试用依赖和占位加载库，12 组初始化与两组故障注入通过。另一次工厂测试驱动全部 19 处调用、17 张表，三个 cookie 使用者共享对象，A/B 和应用、接口统计保持隔离。实际调用次数取决于 L4S 和 CLAT 的初始化条件。没有证明内核规则、联网、JNI 统计或进程间共享可用。
- [独立测试](../test_offline_maps.py)覆盖非目标路径、调用变动、输入摘要与符号链接。[进度校验](diagnostic/netbpf_version.py)分别检查原进程的开表与复用、netstats 的唯一注册和网络策略阶段，持续存活仍须核对服务 PID。不得用表初始化成功代替后续判据。

### J16 迁移验证

2026-12-15 在 4 KiB 页、x86_64、96 个逻辑 CPU 的共享主机上做了三次独立离线联合实验。各轮使用同一份诊断 JAR、1 GiB 内存上限和独立临时数据。**原始 SystemServer 持续存活、ART 和显示验收均未通过。** 未增加完整冷启动次数。

| 条件 | 实际进度 | 失败证据 |
|---|---|---|
| 宿主原值 28/8，PID 上限 256 | vendor BoringSSL 两次自检退出码均为 0 | init 在 SetMmapRndBits 报告第一项不符合 32，紧接着出现致命错误。容器约 100 ms 后退出 0，探针返回 137，未到服务管理器就绪 |
| 临时 32/16，PID 上限 256 | 两项只读检查通过，服务管理器、vold 双接口、SurfaceFlinger 和离线 netd 注册，双 Zygote 启动 | logd 中止，原主 Zygote 退出后重启。没有原始 SystemServer 成员证据。pids.events 的 max 为 3，另一个 PID 报 ART 创建线程失败 |
| 临时 32/16，仅在实验副本把 PID 上限及对应 cgroup 校验调整为 512 | 两份库映射通过，CLAT 保留 47 条诊断，原始 SystemServer 打开 16 张表并复用 cookie 表。netstats 唯一注册、网络策略和 PAC 阶段均有证据 | 进入 ConnectivityService 时找不到 dnsresolver，SystemServer 抛异常，主 Zygote 重启。未取得 netstats 最终归属。pids.events 的 max 为 32，未触发内存 OOM |

第三轮的同一进程先报告未发布 `dnsresolver`，再在 r2 的 `ConnectivityService.java:1101` 调用空的 DnsResolverServiceManager。对应 `SystemServer.java:2344`。原版 netd 通过 resolv_init 初始化解析器，现有离线监听探针未提供这项服务。该轮 ART 记录 114 个包、115 项结果，90 项跳过、11 项执行、14 项失败，产物定位错误 178 次。不可将后续故障全部归因于线程上限。

[启动脚本](test-keystore.sh)在离线内存表模式创建资源前执行[只读预检](diagnostic/init_report.py)，要求宿主 `vm.mmap_rnd_bits=32` 和 `vm.mmap_rnd_compat_bits=16`。脚本不写宿主参数。服务测试失败时从本轮私有普通文件输出已识别的 init 检查点和首个致命错误分类，分开记录容器状态、探针和回收结果。该摘要不判定 Android 开机成功。

两轮临时调整均已回读恢复 28/8，实验结束后没有遗留容器、目标 cgroup、binderfs 或 VKMS。首次加载的 Binder 模块为常驻模块，普通卸载返回 EBUSY，后两次沿用且保持不变。第二轮事后缺少创建事件，第三轮实时采样中断，外层检查均保留失败。第三轮另按同一完整容器 ID 配对创建和销毁事件，未取得有效峰值。

### J16 离线 DNS 原型

2026-12-15 完成独立测试构建和主机验证。[首次独立容器验证](#离线-dns-首次独立容器验证)未通过，第三轮 J16 的失败记录仍然有效。现有 J16、独立监听和联合监听模式继续拒绝发布 `dnsresolver`。

- [专用管理器](diagnostic/rebuild.py)的 `--offline-dns` 与其他服务模式互斥。仅在临时副本重编 Access、main 和 ServiceManager。[权限规则](diagnostic/service_policy.h)要求先由 UID 0 发布 netd，再由同一 Binder 调用 PID 发布 dnsresolver。拒绝替换、重复注册及向隔离进程公开服务。仅 UID 1000 可查询这个新增服务。注册权限和服务表归属分别核验。
- [监听探针](diagnostic/netd_listener.cpp)使用原版 EventReporter、INetd v18 和 r2 的 `libnetd_resolv.so`。启动前要求 userdebug、init 子进程、空能力集、NoNewPrivs、仅回环设备以及未启动完整 netd、BPF 和 Zygote。[独立 RC](diagnostic/offline_dns.rc)只提供 init 继承的本地流套接字 dnsproxyd，将原版 0660 root inet 收窄到 0600 root root。服务默认停用。[离线回调](diagnostic/offline_dns.h)清空网络选择、保留请求 UID、拒绝域名和套接字标记，不转发查询内容。先设置 `ANDROID_DNS_MODE=local` 防止递归，再由原版 `resolv_init` 监听并发布。失败时进程退出。
- `check-dns` 只检查远端句柄、ping、描述符、稳定接口版本和哈希。r2 的 `DnsResolverService::getUnstableInterface` 只允许系统 UID 取得一次扩展接口，留给框架调用。[证据检查](diagnostic/offline_dns.py)要求核对同一发布者、顺序、双方最终归属和独立客户端的实际 PID。客户端按 UID 0、1017、2000、10000、1000 顺序检查，只有最后一项应取得句柄。

**主机验证。** 在 macOS 和 Linux 执行 [8 项测试](../test_offline_dns.py)。使用真实 Unix 套接字，Linux 覆盖监听前后状态，macOS 对不支持的 SO_ACCEPTCONN 验证失败关闭。旧策略联合用例使用精简的平台名输入。最初的原生对照直接编译 r2 的头文件、DnsResolver.cpp 和服务启动函数，用替身记录监听、发布和线程池调用。32 组函数指针组合只有五项齐全才成功，另两组故障分别停在监听和注册阶段。未执行真实 Android Binder 事务。

**构建范围。** 有完整 r2 Siso 输出时，使用 `rebuild.py OUTPUT_PARENT --offline-dns` 和 `build_binder_aidl.py OUTPUT_PARENT --offline-dns TETHERING_APEX`，后者接收已展开的原版 com.android.tethering 目录。本次缓存缺少 system.img、两份原版链接响应文件和部分对象。实际单独提取同版 Ninja 规则，在临时目录生成 AIDL 与跟踪头文件，使用原版源码、工具链、已校验镜像层的系统库及原版 APEX 库交叉链接两个 x86_64 ELF。只在新探针发现 `resolv_init@LIBNETD_RESOLV` 引用，保留 CFI。完整构建脚本尚未在全量输出树端到端运行。

### 离线 DNS 首次独立容器验证

**OBSERVED · 北京时间 2026-12-16 00:01:14 至 00:01:16。** 仅启动一次独立容器，使用只读根、原版 APEX、独立 binderfs、空白临时数据、无网络、1 GiB 内存和 256 PID 限额。没有启动完整 netd、BPF 加载器、Zygote 或 J16。用单独的 `getServiceDebugInfo()` 客户端按名称读取服务表，避免额外的服务查找混入五个客户端的审计。

- init 通过两项随机化检查，logd 和服务管理器就绪。启动探针前两项服务均不存在。init 创建了 0600、root 所有的 `dnsproxyd` 套接字。UID 0 的探针获准注册 `netd`，启动后 126 ms 收到 `SIGABRT`。没有 `dnsresolver` 注册记录。套接字创建不能证明已进入监听状态。
- 验证程序返回 34。未执行五组身份查询，未取得解析库实际映射、两个服务最终归属或持续存活证据。未调用一次性扩展接口。独立原型未接入联合实验，ConnectivityService 进度、原始 SystemServer 存活、ART 和画面仍待实测。
- 内存事件、OOM 和 PID 上限计数均为零。有效资源样本 21 个，另一次采样找不到文件，外层检查保留失败码 71。现场及事后核对同一容器的创建、启动、退出、销毁事件一致。临时参数由 28/8 调至 32/16，1.91 秒后恢复 28/8，计时器已撤销。目标容器、cgroup 和 binderfs 均已回收，常驻 Binder 保持原状，未启用 VKMS。

**原生对照与限制。** r2 的 `DnsResolver.h:44` 定义了代理监听器成员。`DnsProxyListener.cpp:721–738` 在构造时执行 `ADnsHelper_init()`，非零返回会调用 `abort()`。静态链接的 `libdns_helper` 在 `Connectivity/bpf/dns_helper/DnsBpfHelper.cpp:75–77` 依次打开配置、UID 归属和流量节省三张内核表。J16 的 Java 内存表无法提供这些原生文件描述符。原有 32 组回调对照使用了监听器替身，未覆盖这个构造函数。

另在 Linux 主机用同版构造函数、辅助初始化和错误传播源码做对照，模拟开表、监听和 Binder 发布。三张表均可用的对照进入监听和发布。逐表注入 `ENOENT`、`EACCES`、`EPERM` 的九组对照均在监听前触发 `SIGABRT`。本轮日志过滤未包含 `DnsBpfHelper`，也没有崩溃栈。原生开表失败与现象一致，具体失败点和错误码仍未实测。

### DNS 代理构造回归

2026-12-16 在 macOS 和 Linux 上复核。原检查接受了删除构造函数中止条件的源码副本，现已拒绝。使用包含同版 DnsResolver 和 Connectivity 的锁定源码树运行以下命令。

```sh
python3 -B aosp/container17/diagnostic/compare_offline_dns.py "$r2/packages/modules/DnsResolver"
```

[对照程序](diagnostic/compare_offline_dns.py)核验摘要后编译 r2 代理构造函数、`ADnsHelper_init`、`DnsBpfHelper::init` 和原有启动路径。[主机替身](diagnostic/dns_proxy_reference.h)记录开表路径，禁止设置启动属性。三张表依次可用时验证回调矩阵、监听、发布和线程池顺序。每个错误单独核对负 errno，再在新进程验证构造时中止。r2 的错误宏在检查、记录和返回时会重复求值，失败的表应收到三次调用，后续表无调用。两端均复现九组中止。

诊断客户端现在拒绝把 Binder accessor 当成无句柄。两个监听探针已交叉编译为目标文件。主机对照未打开真实 BPF 表，也未验证 Android 进程的实际监听和注册。首次容器失败仍未解除。

### 离线 DNS 专用库对照

2026-12-16，M1-01。原版构造函数在第一张表返回 `ENOENT` 时中止，未进入监听。共享 Linux 主机按需构建的原版 `libnetd_resolv.so` 与封存的 r2 APEX 内容摘要一致。在同一可信构建树中，只读挂载源码与 Siso 输出，在独立可写目录执行[专用构建](diagnostic/build_offline_dns.py)。

```sh
python3 -B "$scripts/diagnostic/build_offline_dns.py" "$output_parent"
```

使用绝对输出路径。脚本核对原版源码、库、对象和响应文件，只替换测试副本的 `DnsProxyListener.o`，保留 CFI 和 LTO。原版和未剥离的诊断库架构、SONAME、动态依赖和导出符号名一致。原版输出摘要未变。构建不会安装库，J16 和正常产品不使用此副本。

[诊断副本](diagnostic/offline_dns.py)调用真实的 `ADnsHelper_init()` 并记录非零状态。只有[专用进程](diagnostic/dns_denial.h)遇到 `-ENOENT`、`-EACCES` 或 `-EPERM` 时才继续初始化并拒绝五类代理命令。正常开表保留原路径，其他错误仍中止。拒绝发生在参数记录、回环地址特例和创建工作线程之前。

运行上节的对照命令即可复测。macOS 和 Linux 上，三张表各注入三种错误，原版九组中止，诊断副本九组均记录辅助函数返回的负错误码，完整回调组依次进入模拟监听、注册和线程池启动。另测回调不全、监听与注册失败、24 组应中止的输入。通过[写入替身](diagnostic/dns_denial_reference.h)检查五类命令入口的错误码、载荷、字节序和写失败。未发送真实域名请求。

**复核后的判据。** 两端均在构造前设置模拟的系统调用返回值，由真实的 `StandaloneDenial` 取值和判断。缺少标记、标记错误、路径错误、读取路径失败、UID 错误和父进程错误分别组合第一张表的三种已知错误。18 组均要求出现错误日志并在监听前中止。开表成功时，六种身份均继续初始化。对照程序去掉新增拒绝分支后逐一比对五个完整命令体，再用占位返回值检查是否进入原路径。实际 Android 进程身份、客户端收发、监听及 Binder 注册仍待验证。

**错误码范围。** r2 宏在检查、记录、返回时对失败的开表表达式分别求值。各表分别注入 `EIO → EACCES → ENOENT` 和 `ENOENT → EACCES → EIO`。六组中原版都中止。专用进程根据辅助函数最终返回值判断，前者拒绝查询并继续初始化，后者中止。诊断日志不证明第一次开表的错误码。实测需同时保留同一进程的 `DnsBpfHelper` 和 `resolv` 错误记录。

管理员非交互检查需要认证，本轮未启动 Android，未调整宿主参数。首次独立容器的确切中止原因仍待实测。后续独立验证需核对原版与诊断库的各自摘要、进程实际映射、原始错误码、真实代理拒绝、两个服务的归属、五个独立 Binder 客户端和原进程至少八秒存活。回退时停用独立副本，保留原版 APEX。

### 复现与 ReDroid 对照

- J16 先在受信任且已生成原版服务 JAR 的 r2 构建树中运行 `python3 -B "$scripts/diagnostic/build_offline_maps.py" "$output_parent"`。核对 DEX 调用点、资源和原版摘要，将独立输出 `dex-withres-aligned/service-connectivity.jar` 放到 `DEBUG_DIR/maps/`，将核验过的 SHA-256 单独写入同目录的 `digest`。使用 J15 的维护组件和修订镜像，选择 `vold-isolate-zygote-pair-netd-version-clat-maps`。相对 J15 只在 APEX 临时副本中再替换这一份 JAR。回退时使用 J15 模式及原版 JAR。每次运行须核对此次的主机授权与资源回收条件。

- J1、J2 用 `vold-isolate-zygote-pair-display`。J3 至 J7 将末段 display 依次改为 display-no-system-other、display-health、display-health-offline、display-health-offline-user0 和 display-health-offline-user0-power。J8 用 `vold-isolate-zygote-pair-supervision`，J9 用 `vold-isolate-zygote-pair-input`，J10 仅对独立副本用 `vold-isolate-zygote-pair-input-protolog`。J11 使用同一独立副本和 `vold-isolate-zygote-pair-aconfig`。J12、J13 分别使用 `vold-isolate-zygote-pair-artd` 和 `vold-isolate-zygote-pair-netd`。J14 使用 `vold-isolate-zygote-pair-netd-version`，复用 J13 管理器及监听探针。J9 至 J15 模式申请 BLOCK_SUSPEND。上述模式均需原 P11 和 B2 的前置条件，不能直接作为产品启动命令使用。
- J15 从受信任的 r2 构建树根目录运行 `python3 -B "$scripts/diagnostic/build_clat.py" "$output_parent"`。独立检查编译差分、导出符号及依赖后，将输出库放入 `DEBUG_DIR/clat/libservice-connectivity.so`，将核验过的 SHA-256 十六进制串单独写入同目录 `digest`。使用 J14 的独立镜像和维护目录，模式为 `vold-isolate-zygote-pair-netd-version-clat`。移除临时副本并恢复 J14 模式即可回退。
- 联合调试管理器在 P11 配置上增加 `--composer --minigbm`，按需依次增加 `--health`、`--power-hal`、`--supervision`、`--artd`。J13 在完整 ART 配置上增加 `--joint-netd`。沿用已核验的 APEX、图形库、用户空间和原有诊断客户端。保留独立目录和每轮输入摘要。回退时移除临时容器和调试挂载，确认临时模块及设备已回收，使用原镜像。
- 独立监听模式用 `rebuild.py` 和 `build_binder_aidl.py` 各自的 `--netd-listener`。将专用管理器与探针放入调试目录下的 netd 子目录。使用 `test-keystore.sh IMAGE_ID PRODUCT_OUT DEBUG_DIR netd-listener`，不传维护目录。联合模式只读复用同一探针，单独使用 joint-netd 子目录下的管理器，不启动模拟客户端。网络监听接口和 netd 完整网络功能分开验收。
- 以 [ReDroid PR #8 的固定提交](https://github.com/RubenDiaz95/redroid-patches/tree/10f0afd331de1ebf367624ff2b62293c6ba453cf)为主，[PR #7 的固定提交](https://github.com/Nredroid/redroid-patches/tree/b24e3d8137c7f52c670c7097b3a10ed4c37bb46d)为补充。[作者报告](https://github.com/remote-android/redroid-patches/pull/8)在 r1 上应用 25 个补丁后开机，ARM 翻译尚未解决。该报告不能外推到本项目的 r2 离线容器。两组补丁中未见直接修改 EventHub 或 ProtoLog 的内容。
- [设备 PR #6 的产品配置](https://github.com/RubenDiaz95/device_redroid/blob/03d70f8cafc1864e70816d1fc3c92ee003072cef/redroid.mk)已列出 memfd、ANGLE、vulkan.pastel、minigbm、Mapper 5 和 AOSP 示例 Health、Power 服务。优先复用这些现成组件。本实验沿用 AIDL Composer 3。对方同时配置了旧 Gralloc 和 HIDL Composer 2.1，[预编译合成器](https://github.com/remote-android/device_redroid-prebuilts/tree/6248d6a71db7222d1b1c4545b90e3850dffca55f)还依赖本产品缺少的 libc++_shared.so。没有直接引入该库或放宽全局 SELinux、Binder 和 seccomp 检查。

## 隔离调试构建与验证

- [重建脚本](diagnostic/rebuild.py) 从本次 Siso 构建的 Ninja 命令、响应文件及源码副本生成临时调试目录。使用[差异补丁](diagnostic/second-stage.patch)重编受影响对象并重链接 init、bootstrap libc 和 servicemanager。需要仅重编管理器时可使用 `python3 -B "$scripts/diagnostic/rebuild.py" "$debug_parent" --reuse-bootstrap "$previous_debug"`，仅限同一构建树中的可信目录。脚本逐项比对调试补丁影响的引导源文件，复用此前的 init 和 libc.so。第六次预读构建图 78.8 秒，重建脚本 10.3 秒。仅重编 Access.cpp、main.cpp，链接保留原 ServiceManager.o。
- 通过 Access 的专用调试环境核验后，管理器从 setupPolling 取得 libbinder 的文件描述符，使用 EXT 和零标志注册，保留 setRequestingSid(true) 和实际 UID。自注册或内核注册失败即终止，普通路径继续使用原版 becomeContextManager。探测脚本提供一次性、仅管理器 UID 可写的普通文件，记录限定服务的 UID 和授权结果。完整验收额外要求 vold 可查询、Zygote 运行和 system_server 存在。
- 在此专用 Ubuntu 主机上，SELinux 未启用。检查用户调试产品、PID 1、内核支持、只读 APEX 及私有 tmpfs 后，调试版允许属性文件不写 SELinux 标签，并对服务启动采用无标签路径。保留 UID、GID、Linux 能力设置及 Docker 隔离。调试版额外限制属性写入，使用 [Binder UID 与服务名规则](diagnostic/service_policy.h)限制服务操作。规则只覆盖早期服务，尚未证明完整授权链。此环境不提供 Android SELinux 等价保护，禁止在其中存放真实应用数据。
- 本次对照的 ReDroid 16 补丁修改了 [libselinux](https://github.com/remote-android/redroid-patches/blob/a5c70c0dd89c12b5027c902ab4182f31d38f3bb7/android-16.0.0_r2/external/selinux/0001-ignore-selinux.patch) 和 [Binder](https://github.com/remote-android/redroid-patches/blob/a5c70c0dd89c12b5027c902ab4182f31d38f3bb7/android-16.0.0_r2/frameworks/native/0001-fix-booting.patch)。本次 AOSP 17 的 external/selinux/libselinux/src/checkAccess.c 在 SELinux 未启用时已有成功返回分支。服务上下文计算、状态初始化及事务上下文仍各有独立路径。
- 重新核对原四分区和指纹摘要后，[归档转换](link_metadata.py)将 /etc 顶层普通文件指向原 inode，目录保留符号链接。两种合成导入都通过了 O_NOFOLLOW 读取、权限和能力验证。真实镜像重新导入后 4,569 条路径全部通过，cgroups.json 和 task_profiles.json 分别与原文件共享 inode。修订归档为原工作目录下的 config.r7ED3Q2g/rootfs.tar，SHA-256 为 `9088c7f5b991bdc4ed794a451e8f83bf9085dfa627164d2d575f0527bfc4a62b`，Docker 镜像 ID 见同目录 image-id。
- [离线提取脚本](diagnostic/apex.py)使用 Python 3.11 以上和本次构建的 deapexer 等工具，只从已核验归档提取实际安装的 40 个包。全部包摘要与产品目录一致，内层清单与展开内容一致，展开后约 529 MiB。生成的 apex-info-list.xml 供只读诊断挂载使用。未验证在线更新、运行时签名链或展开后的原始属主与 SELinux 标签。单独运行 linkerconfig 成功，servicemanager 解析到原版 libbinder.so 和 libselinux.so。无属性环境的 derive_classpath 独立调用中止，已有属性时的调用成功。
- [启动配置](diagnostic/prepare_rc.py)从同一产品的 system 目录生成三个临时 RC 文件。Docker 提供 /dev 和资源限制，不操作宿主挂载及内核日志设备。只读固定 APEX 替代启动时的动态挂载，不支持在线更新。保留 Android 的 perform_apex_config、vold 失败处理和开机判据。[探针](diagnostic/probe.sh)只在一次性容器中取证。
- 在云端源码根目录用 `python3 "$scripts/diagnostic/rebuild.py" "$debug_parent"` 创建新调试目录，记作 `$debug`。为未展开的可信归档执行 `sudo cat "$archive" | python3 "$scripts/diagnostic/apex.py" "$debug"`，已核对的同版 APEX 目录可用只读挂载复用。再执行 `python3 "$scripts/diagnostic/prepare_rc.py" "$PRODUCT_OUT/system" "$debug"`。启动探测的第三个位置参数是这个目录。所有覆盖文件只用于本次实验，不写入分区或原始 Docker 镜像。

## 容器 Binder 隔离探测

在专用 Linux amd64 主机上使用本机 Docker daemon、静态 C 运行库和内核开发头文件执行 `sudo bash aosp/container17/test-binder.sh`。脚本使用两个临时 binderfs 挂载，每个创建三个字符设备，测试完成后释放。临时镜像仅含静态探针。测试不需要 Android 产物、特权容器或 KVM。

2026-12-15 实测直接传递 Docker --device 时 open 返回 ENXIO。改为绑定挂载原始节点，并按每个动态主次设备号单独放行读写后通过。测试容器无网络、根目录只读、移除全部进程能力，检查 /dev/kvm 不存在。未挂载的负例返回 ENOENT，同组重复注册上下文管理器返回 EBUSY。另一组能同时在各自的 binder、hwbinder、vndbinder 注册。12 月 15 日补测第二组，以 UID 1000、无额外能力使用原版 libbinder 优先请求的 BINDER_SET_CONTEXT_MGR_EXT 和 FLAT_BINDER_FLAG_TXN_SECURITY_CTX，三个设备均注册成功。此探针不验证 Android 服务的完整 Binder 事务。

## Binder 跨进程对照

2026-12-15 在同一台 Ubuntu 24.04、6.8.0-138-generic、AppArmor 启用且无 selinuxfs 的专用服务器执行。开机后可用内存 60 GiB、数据盘可用 195 GiB。复查并加载 binder_linux。每组新建独立 binderfs，容器只接收该组的 binder 节点，移除全部进程能力、禁止提权、只读根目录、禁用网络。管理器 UID 1000，四个独立客户端依次为 UID 2000、0、0、2000。各组重复两轮。

| 管理器注册方式 | Linux 同步请求往返 | Android 查询 manager 符合预期 | Android 模拟注册 vold 符合预期 |
|---|---:|---:|---:|
| EXT 请求事务安全上下文，Android 用原版 becomeContextManager | 0/8 | 0/8 | 0/8 |
| EXT 令 flags 为 0 | 8/8 | 8/8 | 8/8 |
| 传统 SET_CONTEXT_MGR | 8/8 | 8/8 | 8/8 |

- [Linux 探针](diagnostic/binder_ipc.cpp)直接操作协议 8，分别打开设备，检查随机请求值、真实 PID、UID、服务端决策和回复。带 `FLAT_BINDER_FLAG_TXN_SECURITY_CTX` 的 EXT 注册成功，所有请求均返回 `BR_FAILED_REPLY`，扩展错误参数为 `-22`，服务端没有收到请求。保留 EXT 只改变此标志就恢复了双向通信。
- [Android 探针](diagnostic/binder_aidl.cpp)在 r2 修订镜像中用同版只读 APEX、原版 libbinder 和现有 ServiceManager.o，替换测试入口及 Access 实现，复用[相同权限规则](diagnostic/service_policy.h)。三组均保留 `setRequestingSid(true)`，管理器自注册均成功。原版注册下，`checkService2` 和 `addService` 都返回 `FAILED_TRANSACTION`（-2147483646），服务端未进入对应的权限判定。其余两组均由服务端收到真实 UID。每组各有四次 UID 0 查到 manager 并成功注册测试对象，另四次 UID 2000 收到空查询结果且注册得到 `EX_SECURITY`，后者有服务端拒绝记录。
- 实验没有运行 init、属性服务、系统的 service 命令或真实 vold。AIDL 客户端直接取得上下文管理器，服务名 vold 只用于测试注册，测试对象不提供存储操作。独立运行时 linker 提示缺少启动阶段生成的 ld.config.txt，三组使用相同环境。结果没有定位到具体内核函数，也未证明第五次启动的全部故障已消除。重复注册的 EBUSY 属于之前的隔离探测，本轮没有另测无管理器状态。
- 负责人随后确认在专用调试环境中对管理器注册请求使用 EXT 且 flags 为 0，保留 UID 检查，不改全局 libbinder 或 libselinux。实际启动结果见[第六次冷启动](#第六次冷启动)。

### 复现

在已加载 binder_linux 的专用 Linux x86_64 编译机上执行。设置 `scripts` 为本目录的绝对路径，`cfg` 为已核验的修订归档目录，`work` 为测试输出目录。在 AOSP 源码根目录分开执行两组命令并记录退出码。脚本会对任一失败事务返回非零，本次两种探针每轮均因原版组失败而返回 1，应逐组核对。

```bash
sudo bash "$scripts/test-binder-ipc.sh"
```

```bash
binary=$(python3 -B "$scripts/diagnostic/build_binder_aidl.py" "$work")
sudo bash "$scripts/test-binder-ipc.sh" "$(cat "$cfg/image-id")" "$cfg/apex" "$binary"
```

[测试构建脚本](diagnostic/build_binder_aidl.py)只在临时目录编译测试入口并重链接测试程序，本次含读取 Ninja 构建图耗时 80.3 秒。未修改 AOSP 源码、已构建的系统分区、原镜像或现有冷启动调试程序。
