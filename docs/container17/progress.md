# 实验台账与更新流程

每次实验结束立即执行，包括主机对照、失败、中断和未启动。统一北京时间，原始日志和地址留在私有工作区。

1. 逐次追加下表，保留并行记录。按问题累计，换机不清零。未启动记录原因和零新增。按[任务授权](../development/agent-workflow.md#docker-适配的任务授权)开展的隔离实验（含主机对照）不限次数。记录新思路、验证结果与回收情况。无新思路、超出授权或资源范围、无法确认隔离和恢复时暂停相关操作。
2. 同步[任务树](milestones.md)对应行的验证层级、证据和[总览](README.md)日期、最近变化与下一步。复核模块、阻塞、技术债和环境，有变化同步修订。回归撤回失效勾选，保留历史。
3. 按[协作流程](../development/agent-workflow.md)核对关联 Issue、PR 和看板，检查链接与公开范围。汇报任务编号、开机位置变化、未覆盖项和权限边界，优先报告未恢复资源。

## 2026 年历史基线

下表汇总既有观察，未重跑。后续每次实验单列一行。

| 日期与任务 | 环境版本与目标 | 实测与开机进展 | 次数及恢复 | 证据与下一步 |
|---|---|---|---|---|
| 12-15 M1-07 | 专用 Linux 冷启动 | 服务退出，未开机 | 十次失败，暂停，旧机释放 | [记录](../../aosp/container17/README.md)，分项验证 |
| 12-15 M1-09 | 联合显示 | 初始化后截图全黑 | 历史汇总，回收未复核 | [路线图](../roadmap.md)，核对已知图层 |
| 12-15 M1-02 | 共享 Linux，J16 | 进入 ConnectivityService 后退出 | 三次未通过，参数恢复，Binder 常驻 | [联合记录](../../aosp/container17/README.md#j16-迁移验证)，先做 01 |
| 12-16 M1-01 | 独立容器注册 DNS | netd 注册后中止，DNS 未发布 | 一次失败，参数恢复，容器回收，采样不完整 | [独立验证](../../aosp/container17/README.md#离线-dns-首次独立容器验证)，定位中止点 |
| 12-16 M1-01 | macOS 与 Linux，r2 主机对照 | 九组注入如期中止，开机未推进 | 零新增启动，无参数变更 | [构造回归](../../aosp/container17/README.md#dns-代理构造回归)，验证离线库 |

## 2026-12-16 · M1-01 离线 DNS 专用库

| 环境与目标 | 实测与开机进展 | 次数及恢复 | 证据与下一步 |
|---|---|---|---|
| 共享 Linux，r2 原版模块 | 构建成功，与原版 APEX 库逐字节一致 | 编译容器退出，无 OOM | [原版对照](../../aosp/container17/README.md#离线-dns-专用库对照)，保留缓存 |
| 共享 Linux，r2 诊断副本 | 仅重编代理并重链，导出符号名与动态依赖一致 | 编译容器退出，原版摘要不变 | [构建入口](../../aosp/container17/diagnostic/build_offline_dns.py) |
| macOS，原版和诊断副本 | 默认编译器缺少标准头，指定 LLVM 后通过，ASan 和 UBSan 通过 | 一次工具链错误已解决，无 Android 启动 | [主机对照](../../aosp/container17/README.md#离线-dns-专用库对照) |
| 共享 Linux，同版对照 | 九组诊断保留错误，五类代理命令拒绝，24 组异常中止，生成源码与编译副本一致 | 无 Android 启动，未改宿主参数 | [对照程序](../../aosp/container17/diagnostic/compare_offline_dns.py) |
| 独立 Android 容器，诊断库 | 只读预检需要管理员认证，未启动，开机位置未变 | 新增零次，独立 DNS 累计失败一次，J16 三次，完整冷启动十次暂停 | [剩余判据](milestones.md)，待独立实测 |
| macOS，诊断日志反例 | 删除错误日志，原测试误通过。改为核对真实日志表达式的级别和负错误码，反例被拒 | 仅改测试临时副本，零新增启动 | [主机日志对照](../../aosp/container17/diagnostic/offline_dns_reference.cpp) |
| macOS，身份及命令体反例 | 第一种身份反例被编译器拒绝，不能判定运行结果。改用拼错的标记变量名，另在原路径前加入提前返回，原测试均误通过 | 两项漏检已复现，零新增启动 | [命令体检查](../../aosp/container17/diagnostic/compare_offline_dns.py) |
| macOS 与 Linux，初次补测 | 两项反例在 macOS 被拒。两端核对五个原始命令体、真实取值逻辑和六组变化的错误码 | 零新增启动，未改宿主参数 | [结果和限制](../../aosp/container17/README.md#离线-dns-专用库对照) |
| macOS，构造前身份反例 | 仅对表缺失漏掉身份判断，原测试误通过。改为构造前注入错误身份，反例在模拟监听时被检出 | 仅改临时副本，零新增启动 | [身份输入](../../aosp/container17/diagnostic/dns_denial_reference.h) |
| macOS，最终复核 | 四种错误副本都被拒。18 组错误身份在监听前中止，六组正常开表对照保留原路径，ASan 和 UBSan 通过 | 零新增启动，开机位置不变 | [主机判据](../../aosp/container17/README.md#离线-dns-专用库对照) |
| 共享 Linux，最终复核 | 八项 DNS 测试及同版原生对照通过，诊断源码与已编译副本一致，原版库摘要不变 | 零新增启动，独立 DNS 仍失败一次，J16 三次，完整冷启动十次暂停 | [剩余判据](milestones.md)，待独立容器实测 |

## 2026-12-16 · NAS 断网分阶段验证

以下为北京时间。NAS 复用 r2 构建缓存，在本地重组镜像。每轮使用独立临时数据。表内的 J 编号均为联合测试，不计作完整冷启动。基线与同名的共享主机 J16 记录分开保留。证据为[脱敏实测摘要及产物指纹](../../aosp/container17/diagnostic/nas/README.md)，原始日志与截图留在私有工作区。

| 时间与任务 | 本轮方法 | 结果与开机位置 | 次数、恢复与下一步 |
|---|---|---|---|
| 前置 · M1-06 | 独立 BinderFS、40 个 APEX、vold、keystore2、软件 KeyMint、ART、双 Zygote、私有 cgroup | 复用已有镜像，SystemServer 启动。原宿主没有 VKMS | 既有分项汇总，完整冷启动零新增 |
| 前置 · M1-09 | minigbm 单平面 memfd、ANGLE、SwiftShader、Ranchu | 跨进程缓冲区和 SurfaceFlinger 双接口通过，720 × 1280。输入、窗口、显示、电源、Health 和高级保护服务进入联合测试 | 只验证软件路径，待确认实际图层 |
| 00:39 · M1-01 | 准备独立 DNS 探针 | 输入缺换行，未进入 DNS 验收 | 清理完成，DNS 验收零新增 |
| 00:47 · M1-01 | r2 原版解析器只替换离线助手，五种 UID 和本地代理拒绝测试 | UID 1000 获得 v18 接口，其余四种无句柄。8 秒后 netd、dnsresolver 同属原 PID 107 | 独立服务通过。此实现与共享主机改代理的诊断库分别记账 |
| 00:51 · J16a · M1-02 | 接入联合管理器 | 校验仍引用旧版管理器摘要，启动前中止 | 复核新产物与三个配套组件，未计入服务失败 |
| 00:53 · J16b · M1-02、05 | 联合 DNS 与原版 Framework | 原 SystemServer 1826 在 ConnectivityService 中止，ART 路径错误 178 次 | NAS 此处首次中止，检查 ART 挂载 |
| 00:55 · J16c · M1-02、05 | 八个应用及框架目录以独立只读卷提供，核对内容和链接数 | 114 个计划包均有结果，90 条跳过、25 条执行，路径错误 0。PID 1877 在取局域网事件环形缓冲区时中止 | NAS 此处第二次中止，定位到 LocalNetEventListener |
| 01:02 · J17a · M1-02、09 | 在隔离 JAR 使用已有空监听器分支，接入原版 bootanim 与 idmap2d | UID 1003 查默认分配器被拒，动画退出 | 动画失败 1 次，限定查询范围 |
| 01:06 · J17b · M1-09 | 增加默认 IAllocator 查询 | mapper/minigbm 查询被拒，动画退出 | 动画累计失败 2 次，核对声明查询 |
| 01:13 · J17c · M1-02、04、05、09 | 增加精确 mapper 查询并延长采样 | 原动画 950 持续运行，三帧各 16,791 个非黑像素、摘要均不同。原 SystemServer 2352 持有 network_management、netstats 和 connectivity。ART 严格检查通过，PID 限额事件 0 | 动画第 3 次通过。等待两个音频服务触发看门狗预警，未进入桌面 |
| 01:24 · J18a · M1-03 | 启动软件音频前检查断网 | 将 bonding_masters 控制文件误作网卡，音频未启动 | 音频启动零新增，改核对 Docker 无网络及仅 lo、零流量 |
| 01:26 · J18b · M1-03 | 重查存储证据 | 证据检查中止，音频未启动 | 音频启动零新增，保留摘要和次序检查，限定日志读取时间 |
| 01:27 · J18c · M1-03 | AOSP ModuleStub 先于 Zygote 启动 | 三个默认 AIDL 接口注册，audioserver 等待 activity，动态端口拒绝 PCM | 音频首轮未通过，调整时序和路由 |
| 01:31 · J18d · M1-03 | 两条 PCM 路由、14 组音量表，确认 activity 后启动原版 audioserver | PID 2549 发布两项媒体服务。SystemServer 2133 完成 AudioService，随后因缺配套设备内部服务在虚拟设备服务退出 | 音频第 2 轮通过，虚拟设备首次失败 |
| 01:35 · J19a · M1-03、04 | 只读挂载同版 companion_device_setup 功能声明，复用原 APK | PID 2106 完成 AudioService、配套设备及虚拟设备服务。BiometricService 构造时报 Gatekeeper 不可用，原进程退出，Zygote 重启钩子重新拉起 audioserver | 虚拟设备第 2 轮通过，Gatekeeper 首次阻塞，联合测试返回 1，无 OOM kill |

J19a 结束后复核测试容器、临时卷、binderfs、临时运行目录均无残留，私有 cgroup 已回收。各轮未手动写入开机属性，实读 `sys.boot_completed` 为空。历史完整冷启动仍为十次失败。仅在显示和系统服务前置验证通过后允许的一次隔离冷启动尚未使用。

### 归档时的主机复核

| 范围 | 方法与证据 | 结果和边界 |
|---|---|---|
| M1-06 · Linux 源码 | [输入生成器](../../aosp/container17/diagnostic/nas_inputs.py)只读比对 r2 输入、两个 minigbm 源文件、音频 Module.cpp、音量表及功能声明。[局域网监听器](../../aosp/container17/diagnostic/build_offline_maps.py)与实测副本逐字节比对 | 通过。两个历史补丁的空白上下文规范化后用 patch --dry-run --fuzz=0 检查 12 个文件，通过。未重编 Android |
| M1-06 · macOS | [NAS 七项回归](../../aosp/test_nas_offline.py)、清单锁定、公开 lint 和 sanitizers 预设 | 通过，3 个需私有应用库的用例未运行。新增 Android 启动 0 次，未完成独立审查或干净环境复现 |
| M1-06 · macOS Binder 复核 | [联合策略对照](../../aosp/container17/diagnostic/nas/policy_test.cpp)使用实测的 284 个平台名称，以 ASan 和 UBSan 编译执行 | 查询、注册、归属和拒绝反例通过。仅运行主机进程，不触发 Binder 或 Android 启动 |
