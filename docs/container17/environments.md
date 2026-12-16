# 环境分工

[历史测试范围](../testing/README.md)。执行前重新核实目标、负载、权限和恢复路径。

- macOS 用于主机测试、源码对照和归档。
- NAS 复用同版构建缓存和本地重组镜像，已执行[断网分阶段联合测试](progress.md#nas-断网闹钟与应用联测)。缺少 VKMS，使用软件显示和软件音频，未接宿主显卡、输入及音频设备。保留原镜像和 Android 16 环境。
- NSL-3 已用于离线模块编译、J16 和独立 DNS。共享主机禁止直接公网下载，四分区续编已停，宿主参数变更单独确认。
- 历史专用云机和磁盘已释放，旧恢复路径失效。
- SDK 模拟器仅提供 ARM64 JNI 对照，版本和容器不同。

## NAS 测试范围

J29a 使用 Android 17 r2 x86_64 userdebug，Docker 断网、只读根、空白临时数据，限 2 个 CPU、1 GiB 内存和 512 个 PID。内存峰值达到上限，任务峰值 463，未触发 OOM 或 PID 限额事件。宿主未启用 SELinux，应用目录的私有挂载检查仅覆盖该环境。

J37b 将容器调度范围、私有只读 CPU 列表和 2 个 CPU 的时间配额对齐。初始化线程池从 16 个线程降到 2 个。J37b 最高观察到 503 个任务，J38a 再度触发限额。配置调整后仍须逐轮核对任务数、内存事件和进程身份，不能由一次未超限推断稳定。

J46a 保持相同资源上限，使用 128 MiB 的临时 /data。按[空白卷设置](../../aosp/container17/diagnostic/nas/README.md#j43-至-j45-的用户解锁与启动峰值)控制缓存进程。峰值 487 个任务，内存峰值 1 GiB，锁屏显示存储空间不足。测试结束后未保留运行中的实例或数据卷。

J50c 起仅为断网副本指定 r2 的 Unix 数据报队列值 2400。核对宿主与副本网络命名空间不同，宿主前后均读到 512。J51a 使用[基础参数生成器](../../aosp/container17/diagnostic/nas_profile.py)时触及一次任务上限。J52a 在启动双 Zygote 前将 `persist.sys.activity_manager_native_boot.bcast_max_running_process_queues` 设为 2，前后台读取一致。未增加副本资源、对外网络或宿主权限。

[分阶段台账](progress.md#nas-断网闹钟与应用联测)逐轮记录临时容器、卷、BinderFS、私有 cgroup 和运行目录的回收情况。[运行边界与回退](../../aosp/container17/diagnostic/nas/README.md#运行边界与回退)记录临时配置。

## 集成镜像的运行条件

[离线包](../../aosp/container17/desktop/README.md)针对同一 NAS 的 Docker 28.5.2、overlay2 和 systemd 委派的 cgroup v2。每轮从镜像重新填充 APEX、应用和框架的只读卷，用户数据只写本轮 tmpfs。辅助容器来自同一镜像，负责保持本轮 BinderFS，主实例只接收三个设备。未替换既有 Android 16 实例或原有镜像。导出再加载验证使用了本机 Docker 缓存，不覆盖空白主机恢复。

I4 及以前的峰值只覆盖主容器。自 I6 离线包起，启动器把两个容器绑定到同一对逻辑 CPU，分别核对 CPU 时间、内存和任务数的实际限制。主容器为 1.95 核、1008 MiB、504 个任务，辅助容器为 0.05 核、16 MiB、8 个任务。两组独立读峰值和限额事件。各自峰值之和只能给出上界。
