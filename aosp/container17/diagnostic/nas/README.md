# Android 17 r2 在 NAS Docker 中的离线联合测试

[实验台账](../../../../docs/container17/progress.md) · [验收条件](../../../../docs/container17/milestones.md) · [历史基线](../../README.md)

**2026-12-16，J19a 停在 BiometricService。** 原 SystemServer 退出，开机属性为空。J17c 有可识别的 Android 动态标志，尚无桌面。下列记录仅覆盖 x86_64 userdebug 分阶段测试。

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

使用[同版本源码](../../../README.md)和可信的 r2 构建缓存。以下命令从 AOSP 根目录执行。`diag` 指向本仓库的 `aosp/container17/diagnostic` 绝对路径，`parent` 是私有临时输出父目录。第一条仅准备源文件。后两条依赖原始 Ninja 图、响应文件和产物，生成单独的管理器和服务 JAR。它们不会启动 Docker。

```bash
python3 -B "$diag/nas_inputs.py" "$PWD" "$parent"
python3 -B "$diag/rebuild.py" "$parent" --platform-services --power-install \
  --composer --minigbm --health --power-hal --supervision --artd --joint-netd --nas-offline
python3 -B "$diag/build_offline_maps.py" "$parent" --nas-offline
```

- [输入生成器](../nas_inputs.py)校验七个 r2 文件和四个生成结果。将 [单平面后端](linear.inc)附到 dumb_driver.c，将[选择条件](init.inc)放入 cros_gralloc_driver.cc。仅在 pastel 且不存在 /dev/dri 时选择该后端。只重编这两个对象，重链 vendor x86_64 的 libminigbm_gralloc.so，核对原版导出符号和依赖。禁止受保护和多平面缓冲区。
- 从 libnetd_resolv.so 原版链接清单中只替换一次 libdns_helper.a，沿用 r2 的 CFI 和 LTO 编译条件。助手仅为隔离进程初始化，拒绝网络查询。此变体与 [build_offline_dns.py](../build_offline_dns.py) 的代理补丁互相独立。JAR 中的[监听器变更](../build_offline_maps.py)核对系统 UID、userdebug、容器标志、离线解析器、宿主 BPF 目录不可见和仅有回环接口。
- [Binder 规则](../service_policy.h)只在显式请求完整的 NAS 联合模式时加入。UID 1003 只查 SurfaceFlinger、SurfaceFlingerAIDL、默认 IAllocator 和 mapper/minigbm。UID 1000 可注册 idmap。UID 1041 仅能注册三个默认音频 HAL 和两个媒体服务，查询限定在这五个名字和指定系统依赖。用[策略测试](policy_test.cpp)核对跨 UID、近似名称、错序、跨 PID、重复注册和列举拒绝。netd 和 dnsresolver 仍需同一 root 进程依次注册。
- [软件音频入口](audio_pcm.cpp)复用同版 AOSP 的 ModuleStub。链接输入包括生成的 Module.cpp、同版 Configuration.cpp、Stream.cpp、SoundDose.cpp、Bluetooth.cpp 和 stub 目录的实现。只留主输入和主输出两条 PCM 路由，使用 14 组原版手机音量配置。按[声明](cm17-audio.xml)和[服务配置](cm17-audio.rc)先启动 cm17-audio，等待原 SystemServer 发布 activity 和 advanced_protection，再启动原版 audioserver。两者均为 UID 1041，不增加实时调度权限。
- J19a 复用已有的 CompanionDeviceManager 包和服务规则，将原版 android.software.companion_device_setup.xml 只读映射到 /system/etc/permissions。未增加配对设备或输入设备。

**复现范围**　仓库包含诊断源码、生成器和主机回归。NAS 的缓存提取、部分增量链接命令和运行脚本依赖私有目录，未作为通用部署入口提交。归档时仅做源码对照和主机测试，未使用整理后的仓库重新编译并启动 Android。

## 运行边界与回退

实测使用只读根、无网络、默认 seccomp、2 个 CPU、1 GiB 内存和 512 个 PID 上限。仅测试容器曾使用 SYS_ADMIN、BLOCK_SUSPEND、apparmor=unconfined、nice=40:40、私有可写 system 子组及三个临时 Binder 节点。测试不连接宿主显卡、输入或音频设备。这些权限不随代码提交自动授予。

停止本轮临时实例，核对带本轮标签的容器与卷、binderfs、运行目录和私有 cgroup 均已回收。保留原始四分区、Docker 镜像、构建缓存和 Android 16 环境。不得借助设置开机属性或替换后的进程判定启动成功。

## 私有证据索引

以下 SHA-256 标识实测产物及留存记录。源码整理后仍需在同版环境重新验证产物和行为。

| 产物或记录 | SHA-256 |
|---|---|
| Docker 基线镜像 | `37ef40fa8073fa4259926c2e4e91733d57b85b8e803f2bfaffc78c410e8532e7` |
| minigbm 软件后端库 | `bd1ad636159d660d133c301bd1e02d1441f78e4a3ca0e15791b21eb4c78a3eb3` |
| NAS 离线 DNS 库 | `a5c7e1e32e10a9a55020f9189f170a83299480d19ec5faed7f120ee3a60a0834` |
| 离线服务 JAR | `d1ffaac77fc64401bd9778a765f887e68529cbb0f36abe8b3c3a55119ae7d349` |
| J17c 画面 PNG | `e56017817fd24843731099cd5d5f3978eaf9ed5e2e75360cca28508822f3478a` |
| J19a 服务管理器 | `72a36bf1834b6a2c7dce4e0da4f307a18bb394dc2035ac5879d30361a522be97` |
| J19a 软件音频模块 | `e34ab9892fa041ee4f49dc4c874b2c0c76550704fea39d299dbdec5217de3340` |
| DNS 与 ART 摘要 | `e4416caed9fda139e998171d6b34cd845b0f062592df12835873ab10cab03a0e` |
| 动态开机标志摘要 | `2ace9634a23bf69d45dd23f0d64dd83c6876e9b01884f0fc4c3f350f9ee7eb77` |
| 软件音频与配套设备摘要 | `4109c0b89d55e0116a3fd868d8d62c8e2c3735844319ef7cf52da65e283fd747` |
