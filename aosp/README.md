# 第一阶段 · Android 17 QPR2 原生参考系统

2026-12-13 已完成源码版本锁定、Linux 工具镜像构建、隔离网络接口检查和 KVM 空虚拟机测试。独立 SSD 上的 reference-a 已同步并核验 1,086 个仓库。完整 AOSP 构建于北京时间 22:14 和 22:34 两次在 Soong 生成 Ninja 规则时因内存不足终止，尚未生成 AOSP 原生参考系统镜像，目前没有自动重试。现已改用 Google 预编译的 Android 17 SDK 37.2 模拟器镜像继续原型验证，ARM64 JNI 探针通过镜像自带的 `libndk_translation.so` 返回 42。该镜像与锁定的 QPR2 源码构建基线存在构建号和安全补丁差异。预编译环境、探针和证据见[运行记录](../prebuilt17/README.md)。完整源码构建、reference-b 独立重建和原生 AOSP 镜像启动验收仍待完成。当前状态见 SSD 工作区的 `stage1.status` 和日志。

这一阶段使用 AOSP 自带的 Cuttlefish 手机产品，先验证原版 x86_64 系统。KVM 负责运行参考虚拟机。下载和编译无需 KVM。下一阶段的 Android 容器直接共享宿主内核，届时再比较内核、挂载、init、SELinux 和图形服务。现有 Android 16 的 Compose、健康检查、数据卷和 Native Bridge 保持独立。

## 版本依据

| 项目 | 固定值 |
|---|---|
| AOSP 签名标签 | [android-17.0.0_r2](https://android.googlesource.com/platform/manifest/+/refs/tags/android-17.0.0_r2)，标签对象 `d40c0472bd677a097185b4a934b80b604fbd0055` |
| platform/manifest 提交 | [8946a827cad2f74782fc4aa96ce9196e56a40d15](https://android.googlesource.com/platform/manifest/+/8946a827cad2f74782fc4aa96ce9196e56a40d15/default.xml) |
| platform/superproject 提交 | [3fb532a2a1be9ce9a9899dad5803b4d07f83547f](https://android.googlesource.com/platform/superproject/+/3fb532a2a1be9ce9a9899dad5803b4d07f83547f)，同名分支的 Git 树，已核对 .supermanifest |
| 构建号 | [CP4A.261205.010](https://android.googlesource.com/platform/build/+/db2af4273fbe327f4d082f92e42193fbbedc3d1b/core/build_id.mk) |
| 发布配置 | [cp4a](https://android.googlesource.com/platform/build/release/+/1dd4bb079b8d31788dded6bb16758b868944e225/flag_values/cp4a/)，Android 17，API 37，完整 SDK 37.2，安全补丁 2026-12-05 |
| 构建目标 | [aosp_cf_x86_64_phone](https://android.googlesource.com/device/google/cuttlefish/+/2258630a0f683a875b0d84c387e9c4cddd69c406/vsoc_x86_64/phone/aosp_cf.mk)，设备 vsoc_x86_64，userdebug |
| 工具版本 | repo v2.74.1，提交 `83eb32ef8758d5f89bdc7237b7513e40cadd1409`。cp4a 指定 JDK 25、Clang r596125，构建时另存实际版本 |

[Linux 锁定清单](android-17.0.0_r2.xml) 包含 1,086 个项目。上游清单的 1,089 个路径与 superproject 的 Git 子模块提交逐一对应，Linux 默认组排除 3 个标有 notdefault 的 Darwin 工具仓库。

首次核验先取签名标签和提交对象，使用 `git clone --depth=1 --filter=tree:0 --no-checkout` 避免下载全部源码文件。逐仓核对 HEAD、签名标签指向的提交和 superproject 的记录。用 [AOSP 发布公钥](https://source.android.com/docs/setup/download/downloading) 验签，确认 manifest 和 1,086 个项目的签名指纹均为 `4340D13570EF945E83810964E8AD3F819AB10E78`。随后用 `repo manifest -r` 导出实际 HEAD。完整检出后和构建前各导出一次，reference-a 两次结果一致。

- 首次导出文件 SHA-256 为 `54129ed6f1e1e2194b1c01e2a1bee417c640029a3d6c32a65da8b0aff16cc26f`。
- 仓库内 XML 仅去除行尾空白，SHA-256 为 `aad9bc2e6687c025a5ba582506fac507fa05a88306f913c2787092f5404bc45f`。保留上游路径、链接、复制规则和浅克隆深度。使用绝对 AOSP 地址，每个项目的 revision 固定到 40 位提交号。
- 完整同步前检查文件摘要。同步和构建时按路径、仓库名、提交号核对集合，并检查每个工作树的本地改动。抽样结果不能通过完整验收。

## 重现

使用独立的可执行、区分大小写的本地文件系统。按 [AOSP 构建要求](https://source.android.com/docs/setup/start/requirements) 准备 x86_64 Linux，建议至少 64 GB 内存，每个全新工作区预留至少 400 GB。两次构建都保留产物时需为两份源码和输出预留空间。宿主需安装 Bash、Git、Python 3、repo 启动器、Docker 和 util-linux。仅在环境探测和启动时需要 /dev/kvm 和 /dev/net/tun。使用有权限访问 Docker 的普通用户运行。

在 Linux 主机的项目根目录执行下面的命令。将 BASE 指向独立目录，避免使用生产数据卷。挂载点名称可以带空格，容器内的工作目录固定为 /work。若外置存储还需检查附加组，可以用 WORKSPACE_GID 指定当前用户已加入且有权读写此目录的组号。

```bash
python3 -m unittest discover -s aosp -v
python3 aosp/verify.py lock
export BASE=/path/to/dedicated/aosp17
./aosp/reference.sh sample "$BASE/sample"
docker build --build-arg BUILD_UID="$(id -u)" --build-arg BUILD_GID="$(id -g)" \
  -t cloudmobile/aosp-build:17-r2 - < aosp/Dockerfile
SYNC_JOBS=1 JOBS=2 ./aosp/stage1.sh "$BASE"
```

[stage1.sh](stage1.sh) 先测试 KVM，随后依次在 reference-a、reference-b 两个独立目录执行同步、编译和冷启动，最后比较两次导出的清单和构建容器镜像 ID。两次构建共用同一个已解析到摘要的工具镜像。任何阶段失败都会停止，查看 `$BASE/stage1.status` 和对应日志。首次运行前确保两个目录为空。重新运行会复用各自的已同步源码和增量编译缓存。需要全新重建时选择新的 BASE。

也可分步执行。只做编译时可以跳过 probe 和 boot。

```bash
JOBS=1 ./aosp/reference.sh sync "$BASE/reference-a"
JOBS=2 ./aosp/container.sh build "$BASE/reference-a"
./aosp/container.sh probe
./aosp/container.sh boot "$BASE/reference-a"
```

同步在宿主上运行，使用 `repo init --standalone-manifest` 和 `repo sync -c --no-tags --no-clone-bundle --optimized-fetch`。如使用镜像站，通过工作区专用的 Git 配置做地址映射，保留清单原文。repo 固定到标签，提示不会自动升级属于预期行为。独立 XML 模式的 .repo/manifests 没有 Git HEAD，部分环境会输出该目录的警告。实际失败以退出码、逐仓校验和工作树状态判断。

[构建脚本](reference.sh) 使用 `source build/envsetup.sh`、`lunch aosp_cf_x86_64_phone cp4a userdebug` 和 `m -j2`，并行数由 JOBS 调整。默认 [容器参数](container.sh) 将编译限制为 4 个逻辑核的 CPU 配额、20 GiB 内存，启动限制为 10 GiB。按本次共享主机容量保守设置，仍可能因峰值内存不足而失败。工具容器仅挂载当前工作区和只读脚本目录，无外部网络、宿主端口映射和 Docker 套接字。

### 共享主机上的低内存重试

2026-12-13 的首次构建在 Soong 解析 Android.bp、生成 Ninja 规则时退出。Docker 记录了 OOM，Siso 记录了退出码 137 和单进程峰值 20,775,284,736 字节（约 19.35 GiB）。日志里的 742/743 只计算引导步骤。原始记录保存在 `reference-a/evidence/failed-20261213T221457/`。

以下参数用于复现本次失败的重试。BUILD_CPUSET 选择宿主允许使用的逻辑核，换机器时按实际编号调整或省略。系统内存上限和交换空间配置保持不变。

```bash
LOW_MEMORY_BUILD=1 BUILD_CPUSET=4-5 WORKSPACE_GID=1000 SYNC_JOBS=3 JOBS=2 ./aosp/stage1.sh "$BASE"
```

Blueprint 用 `env -i` 启动 soong_build，外层设置的 GOMEMLIMIT 不会传入。低内存模式关闭 Soong 增量分析，用 Siso 载入包含原始 bootstrap.ninja 的入口文件，通过[启动脚本](soong-toybox.sh)仅为 soong_build 设置 `GOMEMLIMIT=14GiB` 和 `GOGC=50`。该方式不改动 AOSP 仓库。14 GiB 是 Go 运行时的软目标，容器仍有 20 GiB 的硬上限。若再次出现内存不足，应检查容器的 memory.events 和原始构建日志。

22:22 从实际运行的 soong_build 进程核实两个 Go 参数和逻辑核范围，记录在 `reference-a/evidence/soong-memory-20261213T2219.txt`。22:33:59 容器再次发生 OOM，soong_build 的常驻内存峰值约 19.66 GiB。第 743 步退出码为 137，Siso 最终报告 742 步成功、1 步失败，未生成目标 Ninja 文件。22:34:04 构建服务停止，未配置自动重启。Docker 事件、服务状态、构建日志和校验摘要保存在 `reference-a/evidence/failed-20261213T223404/`。

首次构建中，lunch 返回的 Java 版本为 21.0.4，Soong 的 `out/soong/soong.environment.available` 中 ANDROID_JAVA_HOME 指向 JDK 25。后续构建分别记录两个路径及版本。

### 启动

该版本的 [launch_cvd](https://android.googlesource.com/device/google/cuttlefish/+/2258630a0f683a875b0d84c387e9c4cddd69c406/host/commands/start/main.cc) 依赖单独安装的 /usr/bin/cvd。单实例脚本直接运行同一份源码生成的 assemble_cvd 和 run_cvd，从组装结果读取配置文件和实例目录。工具镜像按固定提交和 SHA-256 下载 [Cuttlefish 能力查询脚本](https://github.com/google/android-cuttlefish/blob/de4c8b977427d96cb387876232f8492e1a765960/base/host/deploy/capability_query.py)，保留上游许可声明。

启动时选择 crosvm、用户态 VSOCK 和软件渲染，关闭客体 TAP 联网、Wi-Fi 和 WebRTC。[run_cvd 仍检查三个 TAP 接口](https://android.googlesource.com/device/google/cuttlefish/+/2258630a0f683a875b0d84c387e9c4cddd69c406/host/commands/run_cvd/validate.cpp)。准备容器仅在临时网络命名空间中用 NET_ADMIN 创建接口，不挂载源码或 KVM，随即退出。实际启动容器丢弃所有 Linux capabilities，ADB 只连接该网络内的 127.0.0.1:6520。测试退出后销毁临时网络。该环境只验证原生系统启动，不评估互联网连接或 GPU 性能。

## 验收证据

| 位置（相对于每个工作区） | 内容与判定 |
|---|---|
| evidence/repo.txt、sync.log、manifest.xml、sync.complete | 工具版本、同步日志、实际提交和成功标记。须通过 `python3 aosp/verify.py manifest 文件路径`，编译及启动前重新导出清单与原件比对 |
| evidence/build-env.txt、packages.txt、build.log、build-image.txt | 宿主内核、构建容器系统、JDK、Clang、软件包、构建命令、日志和工具镜像 ID |
| src/out/target/product/vsoc_x86_64/、evidence/images.sha256 | 原生镜像和每份镜像的 SHA-256。启动前复核摘要 |
| evidence/fingerprint.txt | 从本次产物读取的构建指纹。每次独立构建的增量号可能不同，分别核对 |
| boot.*/ | 每次新建运行目录。保留 launch.log、getprop.txt、logcat.txt、system.txt、surfaceflinger.txt、verification.txt 和停止日志 |

开机必须报告 sys.boot_completed=1、Android 17 REL、SDK 37 和 sdk_full=37.2、指定补丁与构建号、userdebug、vsoc_x86_64、x86_64 主 ABI，以及 ro.dalvik.vm.native.bridge=0。指纹及增量号须与当次镜像匹配。两次独立构建均通过才完成第一阶段。镜像字节级复现和真机一致性另行验证。

该 [BoardConfig.mk](https://android.googlesource.com/device/google/cuttlefish/+/2258630a0f683a875b0d84c387e9c4cddd69c406/vsoc_x86_64/BoardConfig.mk) 还声明了 ARM 的桥接 ABI。这里按 [ART 默认属性](https://android.googlesource.com/platform/build/+/db2af4273fbe327f4d082f92e42193fbbedc3d1b/target/product/runtime_libart.mk) 核对开关，并在 getprop.txt 保留完整 ABI 列表。仅凭列表中的 arm64-v8a 不能判定翻译引擎已经加载。

2026-12-15 独立容器产品已完成四分区全量构建和 Docker 导入校验。[第十次无 KVM 冷启动](container17/README.md#第十次冷启动)通过 Binder、模块提交和 odsign 完成等待，主、次 Zygote 均被拉起，随后因多个服务失败退出。该次冷启动未观察到 system_server、开机完成或有效显示，后续整机重试已暂停。此结果仅适用于 cloudmobile_x86_64，Cuttlefish 参考构建的历史状态保持独立。配置、镜像摘要和验收记录见[Android 17 容器移植](container17/README.md)。

[四服务独立验证](container17/README.md#第十次后的四服务独立验证)确认缩减能力后 lmkd 和 SurfaceFlinger 均能进入原版程序。[两项原版开关对照](container17/README.md#图形预加载与内存监控对照)定位原权限下的挂载失败。延迟监控的 lmkd 通过开机前只读查询，开机后的压力监控仍待验证。

[Docker 双 Zygote 验证](container17/README.md#docker-双-zygote-验证)确认独立挂载空间、真实 ABI 和 PID 应答，以及 system_server 进入容器自己的 cgroup。[P6 至 P11 独立验证](container17/README.md#双-zygote-与系统服务)解决了此前的优先级和共享内存问题，P9 至 P11 连续通过八秒持续性检查。SystemServer 已读取 40 个 APEX 模块，找到原版 installd 并完成电源管理初始化。P11 在 StartDisplayManager 等待 SurfaceFlingerAIDL。

[CPU 离屏绘图](container17/README.md#cpu-离屏绘图)的两帧像素校验通过。[图形独立实验 B2](container17/README.md#合成器与图形缓冲区)使用 VKMS 枚举显示。[联合实验](container17/README.md#系统服务与图形联合验证)在 J12 至 J16 先后遇到黑屏、ART 路径错误和网络依赖缺失。

2026-12-16 [NAS 断网分阶段验证](container17/diagnostic/nas/README.md)首次进入真实 Launcher3 桌面。J46a 原 SystemServer 收到两类闹钟，阶段 1000 返回，动画自然停止。用户 0 解锁后，SystemUI 与 Launcher3 各启动一次，上滑后桌面获得焦点。其他应用仍有异常，完整冷启动与控制台交互待验收，见[近期联测](../docs/container17/progress.md#nas-断网闹钟与应用联测)。

[ReDroid 对照及单次 Linux 实验](container17/README.md#zygote-挂载隔离与-redroid-对照)未发现两份 Android 17 补丁直接修改 Zygote 的挂载空间创建。非特权实验在建立用户映射时被拒。后续 Docker 探针在额外授予 SYS_ADMIN 并解除该容器 AppArmor 限制后验证了两个 Linux 子进程的挂载隔离。
