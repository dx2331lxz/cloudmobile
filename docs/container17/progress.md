# 实验台账与更新流程

每次实验结束立即执行，包括主机对照、失败、中断和未启动。统一北京时间，原始日志和地址留在私有工作区。

[应用启动五轮复盘](#j26a-至-j29a-复盘) · [J29a 启动与回收复核](#j29a-启动与回收复核) · [阻塞与解除条件](blockers.md)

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

## 2026-12-16 · NAS Gatekeeper 与后续启动

北京时间，延续 J19a 的断网、独立数据和回收要求。Gatekeeper 首次阻塞记在 J19a。完整冷启动历史十次失败，前置通过后的一次单独记账。

| 时间与任务 | 方法和证据 | 结果与开机位置 | 次数、恢复和下一步 |
|---|---|---|---|
| 01:58 · M1-03 | 本机核验封存镜像层，NAS 比对 r2 服务源码、J19a 配置与错误摘要 | 有原版 gatekeeperd 和 RC，测试目录未载入 RC，镜像未带软件 HAL。原 SystemServer 2106 在 BiometricService 退出 | 复核既有失败，新增启动 0 次 |
| 02:02 · M1-06 | NAS 提取同版头文件和动态库 | 路径匹配转义导致选中 libc.so 链接，常规文件检查拦截，未用于链接 | 提取首次中止，未编译或启动，隔离此目录，改用精确文件名 |
| 02:03 · M1-06 | 新目录核验四个缓存分片，提取 96 份头文件及 14 份常规库文件 | Gatekeeper、SharedSecret AIDL 和 libgatekeeper 三项与封存镜像一致 | 第二次提取通过，Android 启动 0 次，准备单模块构建 |
| 02:04 · M1-06 | NAS 增补 SecureClock 头，r2 三个软件 HAL 源文件及 x86_64 scrypt 编译链接 | 首次通过，产物 SHA-256 `3b034fffb69b747e3d56e9c7a54cef09c3a5a1c357868dad792c86f24b308f37`，9 个动态依赖 | 未改原镜像，Android 启动 0 次，待联合验证 |
| 02:05 · M1-06 | macOS Binder 策略前测，默认编译器缺 cassert，改用项目 LLVM | 原策略未审计 Gatekeeper，新增断言如期失败 | 工具链已恢复，TDD 基线，Android 启动 0 次 |
| 02:05 · M1-06 | macOS LLVM [联合测试](../../aosp/test_nas_offline.py)，启用和不启用 Gatekeeper 两个版本 | 七项通过，核验三项精确名称、查询、注册时序与归属反例 | 主机策略前测已修复，启动 0 次，待编译管理器 |
| 02:06 · M1-06 | NAS r2 构建 Gatekeeper 联合管理器 | 首次通过，导出与依赖一致，SHA-256 `82cbfed6e48f68b9dfb15ced59c8022c369256578458c19d5181538608dbb425` | 原镜像未改，Android 启动 0 次 |
| 02:11 · J20a · M1-03 | r2 软件 HAL、两份 VINTF 片段，原 gatekeeperd 独立启动 | HAL 76 发布两项服务，keystore2 77 查询两个参与方，协商完成。守护进程 261 查询 HAL，身份采样第 609 行中止，未到 Zygote | 含 J19a 累计 2 次未通过。无 OOM，临时容器、卷、BinderFS、私有 cgroup 已回收。分开采样身份字段 |
| 02:14 · J20b · M1-03、04 | 用相同 UID 核对可执行路径，另查 init、UID、能力、描述符、Binder 归属 | 软件 HAL 88、gatekeeperd 249、keystore2 89，双参与方协商通过。原 SystemServer 2223 查询 Gatekeeper，注册 lock_settings、biometric 和 auth，完成阶段 500。PackageManagerService.systemReady 调用 IApexService.getSessions 被拒，原进程退出，开机属性为空 | Gatekeeper 第 3 轮越过，APEX 会话查询首次阻塞。未确认服务全程存活。无 OOM，容器、卷、BinderFS、私有 cgroup 已回收 |
| 02:15 · PSI1 预检 · M1-06 | 生成分项脚本时外层 Shell 提前展开命令 | bash -n 拦截，修正引用后通过 | 未启动，零新增 |
| 02:16 · PSI1 · M1-06 | 核对私有 cgroup 的 memory.pressure 绑定与 inode，原版 lmkd 只保留 DAC_OVERRIDE 和 KILL，设置 2000 ms 窗口属性 | 挂载一致，PID 951 为 some 注册时写入被拒（errno 1），86 ms 后退出，未到 Zygote。无 OOM，容器、卷、BinderFS 和私有 cgroup 已回收 | 私有 PSI 第一次未通过，含历史累计三次失败，核对 r2 实际窗口和内核要求，完整冷启动零新增 |
| 02:17 · M1-06 | NAS 核对 r2 的 AIDL、会话目录和原版配置，缓存 90、116 提取 21 份头及动态库 | 库及 40 项清单 XML 与 J20b 一致 | 未启动，准备独立副本 |
| 02:19 · M1-06 · macOS 前测 | 增加目录和服务归属测试 | 缺头文件如期失败 | TDD 基线，无 Android 启动 |
| 02:19 · PSI2 · M1-06 | 保留 2000 ms 和原能力，在私有 system 子组绑定 memory.pressure，复核容器内外 inode | 原 lmkd PID 985 五组能力均为 0x22，确认 PSI 初始化成功，间隔至少 8 秒两次 LMK_GETKILLCNT 同 PID、UID 1069 返回 0。mlockall 和实时调度未成功 | 含历史两次、PSI1 共三次失败后第 4 次通过开机前验证。退出码 0，无 OOM，容器、卷、BinderFS、私有 cgroup 已回收。未启动 Zygote，未加压 |
| 02:19 · M1-06 · macOS | NAS 主机八项回归 | 通过，覆盖拒绝缺失、非空、符号链接、错误服务归属 | 无 Android 启动，待联合验证 |
| 02:20 · M1-06 | NAS 增量编译只读 APEX 服务，复用 r2 AIDL 和原 40 项清单 | 13 个动态依赖，SHA-256 `a36d6eac64c5d2e5fac8dc9009f89ce2181bd7bec74a1b2fd533de093a743852`，仅联测显式启用 | 首次编译通过，Android 启动 0 次 |
| 02:22 · M1-06 · macOS | 公开 lint、AOSP 清单、sanitizers 预设 | Python 149 项中 146 通过，3 项缺私有应用输入跳过。两套 CTest 各两项通过 | 仅主机，启动零新增，预设不覆盖 Android 进程 |
| 02:23 · J21a · M1-03、04、05、06 | 合并 PSI2、Gatekeeper 和 APEX 只读副本，校验私有目录、五种 UID 及非 Framework 调用拒绝 | lmkd 939 注册 PSI。原 SystemServer 2405 查得空会话，阶段 520 通过。阶段 550 在 NetworkStatsService.systemReady 注册流量告警时收到 UnsupportedOperationException，原进程退出。ART 快照 89 跳过、25 执行、路径错误 0，严格检查因系统进程异常未通过 | APEX 第 2 轮查询通过，开机通知未覆盖。流量告警首次阻塞。开机属性空，退出 1，无 OOM，容器、卷、BinderFS、私有 cgroup 已回收 |
| 02:24 · M1-03 · macOS | 离线告警补测，首次缺少处理函数，随后只处理原始调用点的 UnsupportedOperationException，保留原调用和其余 catch | 初始失败，补测通过。重复、参数变动和二次编辑均被拒绝 | 预期前测，启动 0 次 |
| 02:25 · M1-03 · NAS | 仅增量构建断网告警 JAR，核验 r2 输入、构建命令、非 DEX 资源和原 JAR | 首次编译通过，SHA-256 `8b7bceb0dbefbdf4e01cde54dcd639446960b489d45620d75f48cdb63dfb79ea`，未改 netd | 启动 0 次，待联合验证 |
| 02:30 · J22a · M1-03、04、05 | 第 2 轮流量告警。双 Zygote 2294、2187 与原 SystemServer 2353 采样间隔 10463 ms。lmkd 939 通过，APEX 返回空会话 | 断网拒绝保留，告警不再致命。阶段 550 的 AdbService.Lifecycle 对空对象调用 systemReady，原进程退出。观察到 SystemUI 壁纸进程启动请求，窗口服务取样中止。ART 早期 110 条，未执行全量检查，开机属性空 | AdbService 首次阻塞。退出 1，无 OOM 或 PID 限额事件，容器、卷、BinderFS、私有 cgroup 已回收。核对同版构造依赖 |
| 02:34 · J23a · M1-03、04、05 | 核实测试镜像精简 RC 漏建 /data/misc/adb，UID 1000 在私有 tmpfs 新建 0700 空目录，并在 AdbService 创建前将临时 USB 配置设为 none。未启动 adbd。双 Zygote 2316、2218 与原 SystemServer 2389 短时稳定 10395 ms | AdbService 构造成功，阶段 550 返回。NetworkManagementService 设置防火墙类型被拒，随后 ConnectivityServiceThread 未处理 setNetworkAllowlist 的拒绝导致 SystemServer 退出。连续记录 114 包、90 跳过、25 执行、路径错误 0，发生致命异常，未通过整轮验收 | AdbService 第 2 轮通过。用户网络列表首次阻塞，累计两轮因离线 netd 拒绝退出。开机属性空，返回 1，无 OOM、PID 限额事件，容器、卷、BinderFS 和私有 cgroup 已回收 |
| 02:36 · M1-03 · macOS 与 NAS | r2 用户网络列表的缺失处理函数前测失败，补入仅处理空列表的断网检查。重复插入、非原调用和未选断网模式的反例通过。NAS 复用原构建命令，核对资源和原 JAR | 离线副本首次编译通过，SHA-256 `da844e72c01461c80e21d5b36d9030e4a5f085beab8d18e62b926a0bdf2d858f` | Android 启动零新增，防火墙操作仍拒绝，待联合验证 |
| 02:38 · M1-06 · macOS 与 NAS | 将 PSI2 的 lmkd 服务声明转换纳入输入生成器，补测错误身份、额外能力、缺失 critical 和重复转换 | 前测缺函数，复测通过。NAS 从 r2 源码生成的 RC 与 PSI2 及 J24a 入参一致，SHA-256 `3ff0020df770c8c403936d6abfa7d1a0cde5bfa4bb68cfd4ed6f64caa35d547f` | 仅文件对照，启动零新增，未改属性触发器 |
| 02:39 · M1-06 · macOS | 公开 lint、AOSP 锁定清单、sanitizers | Python 152 项中 149 通过，3 项缺私有输入跳过。两套 CTest 各 2 项通过 | 本机回归，未新增 Android 启动 |
| 02:39 · J24a · M1-03、04、05 | UID 1000 私有空目录，Zygote 前关闭实例 USB 调试配置，断网 JAR 复查空列表并记录 netd 拒绝 | 原 SystemServer 2494 通过阶段 550 和列表拒绝处理，PermissionMonitor 调用 networkSetPermissionForUser 被拒后退出。双 Zygote 2414、2286 采样 10428 ms，替换进程 3913 不能复用一次性 DNS 接口。ART 89 跳过、25 执行、路径错误 0。开机属性空 | 空列表第 2 轮通过，权限通知首次阻塞。累计 3 轮因离线 netd 拒绝退出。脚本返回 1，无 OOM、PID 限额事件，容器、卷、BinderFS、私有 cgroup 已回收 |
| 02:41 · M1-03 · macOS 与 NAS | UID 网络通知补测前测失败，复测保留两次调用、两次断网复查及原撤销路径，重复、错序条件与缺断网选项均拒绝。核对 r2 原始输入与资源 | NAS 首次构建通知副本通过，SHA-256 `4a0b5372f2ca118b7413da92b833116ec2e86060fc731cf94831b1da7a8fbc30` | 未增加网络能力，Android 启动零新增。J24a 连续记录较 J23a 缺 SimAppDialog 一条，未判断为优化失败或采样丢失 |
| 02:43 · J25a · M1-03、04、05、06、08 | 原 SystemServer 2464 通过阶段 550，确实发出两次 UID 网络通知，均保留 netd 拒绝。临时 USB 为 none，无 adbd。空白容器指纹与封存镜像 vendor 构建指纹一致 | 主线程初始化回环事件监听时缺少 BPF ringbuf，LoopbackEventHandler::GetPoller 中 SIGABRT。SystemUI 3646、权限控制器 3652 在 Zygote 子进程读取 /data/user 标签时因 ENODATA 中止。两套私有应用目录存在，/data_mirror 缺 CE 和 DE 映射。ART 88 跳过、24 执行，路径错误 0 | UID 通知第 2 轮已处理，两项新阻塞各 1 轮。累计 3 轮因 netd 拒绝退出，另有本次原生监听中止。开机属性空，退出 1，无 OOM 或 PID 限额事件，容器、卷、BinderFS、私有 cgroup 已回收 |
| 02:45 · M1-03 · macOS 与 NAS | 已核对 J25a 原生栈和 r2 唯一回环消费入口。前测缺实现，补测保留 SDK 条件、隔离复查、局域网监听处理和权限等待，变更调用及重复插入均拒绝 | NAS 副本首次构建通过，SHA-256 `aef8546488cd991f72c96b9392af4b1cb82d706bea4bda0c0c811f277e87470e`。未载入 BPF 或请求宿主网络 | Android 启动零新增，等待联合验证。授权仅覆盖无 SELinux 实例的标签兼容与限定预装组件查询 |
| 02:47–02:49 · M1-08 · NAS | 首次缓存目录只读索引缺参数，补入归档根后，核实第 59 分片原始 64 位 runtime、响应文件与第 100 分片模块编译规则。依赖分片按 SHA-256 核验并提取 | 原库摘要 `fe21fb625e7f46a902435b27d0b21c356b6c451aa36d090fe08f67f75686b2a1` | 只读定位与私有副本，Android 启动零新增 |
| 02:50 · M1-08 · macOS 与 NAS | 标签前测先发现模块导入问题，修正后确认缺函数。补入双 ENODATA 和 userdebug 限制，本地通过。NAS 首次生成因应用与 SDK 沙箱存在相同注释而拒绝，改为匹配整行缩进，双注释反例通过 | 原版挂载路径和 SDK 沙箱保持不动 | 生成阶段失败一次，未启动，待重链 |
| 02:51 · M1-08 · NAS | r2 原始 SHA 校验，单对象重编，单线程 ThinLTO 重链。无 SELinux 且私有实例双开关、用户 0 的应用、两个标签均缺失时才省略重标记 | 新库 `5750ce51dd2ef7b54ec5c51cf1779c32951f89f19f438734ed6bfd5ad1a602c0`，1,850 个导出符号、SONAME 和 105 项依赖一致。保留原有 UsePerAppMemcg 弃用提醒 | 第二轮构建通过，未启动。检查实际挂载、应用身份和查询 |
| 02:53 · M1-08 · macOS 与 NAS | 新增仅限三包逐次查询。前测缺头文件，补入 r2 packages.list 的包名、UID、系统来源和 DE 目录属主核验，拒绝多包共享和残缺记录。NAS 依据 r2 服务管理器增量编译 | 主机 17 项通过。服务管理器 `fb8b951e5c3e5d7209d79caaa97ccd8dc828daac708ddeeaa9954aee342fb7c0`，导出和依赖不变 | Android 启动零新增。只查询，不改应用注册和列举。准备联测 |
| 02:57 · J26a · M1-03、04、05、08 | 同版标签与回环副本，四项镜像挂载设备与 inode 匹配。双 Zygote 2490、2349，原 SystemServer 2577。ART 阶段快照通过 114 包、90 跳过、25 执行、路径错误 0。两次未知应用 UID 探针均拒绝 | ConnectivityService 就绪，阶段 600 返回。MobileDataStatsHandler 读取移动流量，在 swapActiveStatsMap 的 synchronizeKernelRCU 报 -97，原 SystemServer 退出。SystemUI 3791 和权限控制器 3797 均完成私有应用数据挂载，随后 createProcessGroup 因 ENOENT 中止，未进入应用查询 | 回环与缺标签第 2 轮越过。统计同步和应用 cgroup 各首次阻塞。开机属性空，返回 1，无 OOM 或 PID 限额事件。容器、卷、BinderFS、私有 cgroup、运行目录均已回收 |
| 02:59 · M1-03、08 · macOS 与 NAS | 空接口统计补测先因缺函数失败，随后通过。原网络栈权限检查与接口枚举后，仅在确认断网且结果为空时不读取内核统计。JAR 首次编译通过，摘要 `3c541e686b7381d8b552b99a26cf9c5757c066f8f6ac582586d051c313cdae88` | NAS 无系统 cc，改用原断网编译容器，默认、私有 PSI、PSI 加 apps 三种配置均通过，孤立 apps 选项被拒。编译容器已退出 | Android 启动零新增，核对私有 apps 子组与 600 后进度 |
| 03:00 · J27a · M1-08 | Gatekeeper 协商通过。核对 r2 源码发现通知注册、声明枚举与查询共享 canFind，原实现可能连带开放非查询路径。在存储阶段主动中止 | 未启动 Zygote，未触发应用 UID 授权、统计空接口路径或新 apps 子组。无 OOM 或 PID 限额事件，容器、卷、BinderFS、私有 cgroup 和运行目录全部回收 | 返回 129，保留一次联合启动中断。应用授权分阶段验证按本轮已占一次，统计同步与应用进程组仍各 1 次阻塞。改用已发布服务的直接查询点 |
| 03:02 · M1-08 · macOS 与 NAS | T4 复核通知订阅及声明枚举的共用入口，新反例前测失败。将特殊判断移至 tryGetBinder，只允许已发布的服务，缺句柄时禁止惰性拉起。保留 canFindService、canAdd、canList 原规则 | 本机 18 项通过，NAS 构建 `8614aa6f21ff0c4a40e72cd2a476a687e0c93ea695267e82c09a52a2ce1b20be`，导出和动态依赖一致 | 未启动。J26a 旧副本的两个探针均拒绝，J27a 在应用启动前已回收，均未出现来自应用的授权成功 |
| 03:04 · J27b · M1-03、04、05、08 | apps 子组与实例内外 inode 匹配，父组只读。原 SystemServer 2574、双 Zygote 2494、2361 采样 10489 ms。移动接口为空，无需读内核统计，阶段 600 计时结束。ART 89 跳过、25 执行、定位错误 0，未完成严格复查 | 阶段 600 的并行任务 TrustManagerService 通知 IKeystoreAuthorization.onDeviceUnlocked 时被拒，系统进程退出。SystemUI 和权限控制器越过创建进程组，分别在 CustomizationProvider 依赖注入、SearchManager 空对象处退出。仅两次负探针有应用审计记录，未能证实真实查询 | 统计同步与 apps 子组第 2 次实际触发时越过。解锁通知和应用初始化各首次阻塞，含 J27a 中断保守计应用授权验证 3 轮。开机属性空，返回 1，无 OOM、PID 限额事件，容器、卷、BinderFS、私有 cgroup 及运行目录已回收 |
| 03:07–03:11 · M1-03、08 · NAS | 只读核对同版授权接口、错误码 6 和 init 原始收尾。核验并提取模块规则、响应文件、私有重链依赖及匹配 APK 的 R8 映射，原平台 libbinder 1,189 个导出。首次按行筛选未定位，按类和行号范围复核，SystemUI 第 2035 行落在 KeyguardManager 工厂 | r2 KeyguardManager 需要 trust、notification，SearchManager 需要 search。J27b 主线程缺 InstallSystemProviders 起始行，触发提前取证，缺失记录不作未查询的证据 | Android 启动零新增。应用授权验证已用 3 轮，补足完整审计和拒绝回复反例后再测 |
| 03:12 · M1-03、08 · macOS | 新增原进程身份、事务、负载和两项查询的反例。前测 19 项中 2 项未过，旧规则拒绝 SystemUI 的 trust，尚无空通知识别函数 | 重现缺口，开机位置不变 | Android 启动零新增，待实现和复测 |
| 03:13 · M1-03、08 · macOS 与 NAS | 19 项主机测试通过。r2 接口和枚举摘要校验后重链 keystore2 私有库，导出 1,189 项、依赖和 SONAME 不变，摘要 `5aea419f5f5a69c463db1cc47f6eb83a01c5fa07014165ab46e1a985a1b3d9a2`。通知仅改变拒绝的编码 | 按同版 SystemUI 依赖和权限控制器 SearchManager 核对服务名。服务管理器 `013a34ceb977b3500a0ca7f3da2390fbcdb8e015c23c5c8e533e01c8f70427f2`，导出和依赖一致 | 两次增量构建均首次通过。Android 启动零新增，应用授权验证已用 3 轮 |
| 03:15 · M1-03、08 · macOS 与 NAS | 核对分阶段脚本语法、封存私有库和启动片段，原 r2 init 收尾紧随 odsign.key.done 等待，实例前检查测试容器、卷、BinderFS 均为零 | 预检通过，未改原镜像 | Android 启动零新增，下一步 J28a |
| 03:17 · M1-03、08 · macOS | 新增互斥选项、来源漂移和交叉包名反例。公开主机 160 项 Python 中 157 通过、3 项缺私有输入跳过，2 项 C++ 在 debug 与 sanitizers 均通过，lint 与锁定清单通过 | 未使用真实凭据和设备 | Android 启动零新增 |
| 03:18 · J28a · M1-03、04、05、06、08 | 原 init 在 odsign 完成后关闭密钥启动阶段。原 SystemServer 2567，双 Zygote 2487、2361，间隔 10449 ms。ART 严格阶段复核 114 包、90 跳过、25 执行、路径错误 0。捕获 32 项查询，原 SystemUI 3816 和权限控制器 3822 按包和 UID 取得 trust、search。原 keystore2 拒绝空通知并回复 6，原进程越过并行任务 | 阶段 600 之后用户 0 首次初始化合成密码，getSecurityLevel 被拒，LockSettingsService 引发原 SystemServer 退出。双应用随后 DeadSystemException。NetworkStack UID 1073 因无法取得 activity 单独退出。开机属性空，1 GiB 限额触顶，无 OOM 或 PID 限额事件 | 空通知和原双应用空对象第 2 轮越过。用户初始化、NetworkStack 各首次阻塞。应用授权共用 4 轮，剩 1 轮，完整冷启动零新增。返回 1，容器、卷、BinderFS、私有 cgroup、运行目录已回收 |
| 03:20–03:21 · M1-08 · macOS 与 NAS | J28a 带 HOME 的原生启动记录指向 Provision。ART 路径确认 Launcher3QuickStep，其同版 LauncherRecentsModule 对 KeyguardManager 明确要求非空。旧三包策略在 Provision 反例上失败 | 补入经核实的 Provision 基础查询，以及 Launcher 的 trust。按包、服务、来源和共享 UID 的反例通过。UID 1073 同时关联两个包，保留拒绝 | Android 启动零新增，应用验证仍 4 轮，完整冷启动未新增 |
| 03:22–03:23 · M1-03 · NAS | 按同版构建缓存摘要定位 keystore2、libkeystore2 和 legacykeystore 三个 Rust 模块。首次按整串路径定位依赖时找不到 protobuf-support.rlib | 未编译。核对相邻分片的目录排序与响应文件 | 缓存提取首次未完成，Android 启动零新增，仍为 J28a |
| 03:24 · M1-03 · NAS | 发现归档按路径分量排序，修正临时检索后核对所有分片边界。按摘要提取 141 个 rlib、三份链接响应和 Rust 工具。复核 r2 的首次密钥初始化、vold 与用户启动调用路径 | 第二次提取完成，未使用用户数据 | Android 启动零新增，构建待验，应用验证剩 1 轮 |
| 03:26 · M1-03 · NAS | 为核验原诊断 keystore2 的重建路径，从上级目录执行私有工具时找不到同级输入模块 | 在加载构建规则前失败，未编译，改用工具与输入同目录 | Rust 对照准备 1 次，Android 启动零新增 |
| 03:27 · M1-03 · NAS | 修复输入模块路径，原诊断版两个 Rust 库编译通过。二进制链接前编译器报告缺同版 AFDO，已核实锁定源码目录内原文件摘要 | 未移除采样优化，待补入正确相对路径 | Rust 对照准备第 2 轮，Android 启动零新增 |
| 03:28 · M1-03 · NAS | 保留原版 AFDO 和构建选项，基于前两个已校验的 rlib 重链原离线维护副本，40 项模块 DER 校验一致，导出 0 项、动态依赖 14 项不变 | 原诊断配置对照产物 `694437efb53954e000a108e1377efd4415024620f5cd6a53331ae4a22e41f882`，未装入容器 | Rust 对照第 3 轮通过。Android 启动零新增 |
| 03:29 M1-03 主机反例 | 新增未锁定源码、选项冲突和同版 AIDL 方法范围用例 | NAS 套件 21 项中 2 项未通过，缺少构建模块和方法判定 | 仅主机测试，应用累计 4/5，冷启动零新增 |
| 03:34 · M1-03 · macOS | 两项失败反例修复，NAS 21 项主机对照通过。核对 r2 首次初始化、回滚保护降级、vold 和无密码用户流程。检查同版方法号、原进程标识、空通知与非空通知分离 | 仅验证选项和头部筛选，尚未验证 Rust 服务与实际初始化 | 未启动，应用 4/5，冷启动零新增 |
| 03:34 · M1-03 · NAS | 同版 AIDL 与 r2 Binder.cpp 校验后重链私有库 `b48994d41b87d90d62b74b4832162065b4136ff00cb8f220f3190ff42d2d881f` | 1,189 个导出、9 个动态依赖与 SONAME 一致，首次构建通过 | 未装载，应用 4/5，冷启动零新增 |
| 03:34 · M1-08 · NAS | 按 J28a 的 HOME 请求和同版 Launcher 依赖重建服务管理器 `0a697effaa2864c5ec3941332ed699f84e72ed0aea7318596ea428651de0e9aa`。保留共享 UID 1073 拒绝 | 导出 2 项和动态依赖一致，首次构建通过 | 应用累计 4/5，未启动，未接触已有用户数据 |
| 03:35 · M1-03 · macOS | 用 Rust 编译本次用户的状态与身份检查，覆盖空目录、已有数据、替换进程、不同 UID、不同用户、重复初始化、异常返回和单次无密码启动顺序 | 四项主机测试通过，仅使用测试元数据，无真实密钥 | Android 启动零新增，应用 4/5 |
| 03:38 · M1-03 · NAS | 同版软件 KeyMint 输入和 40 个模块 DER 锁定，增量编译用户 0 专用 libkeystore2、legacy 和 keystore2。私有副本 `009d74038cb6943e6dd350fae93c92e59bcc1b99747cc4db4f8548fbc315dff9` | 首次编译通过，导出 0 项和 14 个动态依赖不变。原镜像与归档未改 | 未运行，应用 4/5，完整冷启动零新增 |
| 03:39 · M1-03 · macOS | `check.py --lint`、`verify.py lock`、sanitizers 预设通过。Python 162 项中 159 通过、3 项需私有输入跳过，含 Rust 子测 4 项。debug 与 sanitizers 的 C++ 各 2 项通过 | 仅主机回归，未覆盖用户初始化实机路径 | Android 零新增，应用 4/5，冷启动未新增 |
| 03:40 · M1-08 · NAS 只读与 macOS | 复读 J28a 的完整应用采样发现另一次被捕获的 SystemUI 依赖注入失败。匹配 APK 的 R8 第 964 行是 PowerManager，r2 注册器还要求 thermalservice。另有 SystemUI 的 slice 与权限控制器的 legacy_permission 查询被拒 | 该空对象不同于 J27b 的 KeyguardManager，J28a 仅越过前两项。新增主机反例在 thermalservice 失败 | 未运行应用，仍为 4/5，纠正下游对 J28a 的范围描述 |
| 03:40 · M1-08 · macOS | 仅 SystemUI 增补 thermalservice 与 slice，权限控制器增补 legacy_permission。复核按包、精确服务、实时 UID、共享 UID、未授权服务反例 | 主机反例通过，真实调用未验 | 零新增 Android 启动，应用 4/5 |
| 03:40 · M1-08 · NAS | 对三项具体需求增量重建服务管理器 `1d074cab19c7c1deb4b935e30be26db547cb2d9e528f595975ad656aeeaf606e` | 导出与依赖一致，保留 UID 1073 拒绝和原查询审计 | 仅构建，应用 4/5，完整冷启动零新增 |
| 03:42 · M1-03、07 · macOS | 准备只读临时副本和自然完成采样。首次生成命令未执行，改正转义后分阶段脚本语法未通过，冷启动预览脚本语法通过 | 未上传或执行，检查插入行边界 | 联合、应用和完整冷启动均零新增，应用 4/5 |
| 03:42 · M1-03、07 · macOS 与 NAS | 修正分阶段观察循环前换行。两个脚本语法预检通过。核对三份部署摘要、空白 tmpfs、断网、2 CPU、1 GiB 和 512 PID、只读原镜像、无手写完成与动画退出属性 | 试验容器、卷、BinderFS、运行目录均为零，恢复路径已核对 | 应用累计 4/5，冷启动零新增 |

### J29a 启动与回收复核

| 时间与任务 | 方法和证据 | 结果与开机位置 | 次数、恢复和下一步 |
|---|---|---|---|
| 03:45 · J29a · M1-03、04、05、06、08 | 原 SystemServer 2580、双 Zygote 2506 和 2380 间隔 10153 ms。早期 ART 快照不全，随后严格复核 90 跳过、25 执行、路径错误 0。软件 Gatekeeper 协商、空白检查和原 init 收尾通过。第一把锁屏保护密钥导入成功，原 vold 61 收到用户 0 保护请求，keystore2 64 报初始化成功，原 LockSettingsService 确认完成 | 已越过 J28a，进入 StartSystemUI 并启动 Provision。SystemUI 3793 读取锁屏类型时服务为空，系统进程在 PendingIntent.isActivity 处空对象退出。NetworkStack、SE 和电话进程未取得 activity。开机属性空，odsign 验证 0，未证明 CE 加密和后续解锁 | 首次用户初始化第 2 轮越过。应用授权累计 5/5 暂停，完整冷启动零新增。脚本返回 1，回收输出确认容器、卷、BinderFS 为零、私有 cgroup 已释放。独立读取一次超时，待复核运行目录 |
| 12:03 · M1-03、08 · J29a 回收复核 | 两次只读复核 SSH 连接超时。运行会话返回码 1，已取到回收钩子终态 | 系统进程及应用异常栈和运行目录仍需独立复核 | 未另启容器，应用 5/5 停止 |
| 12:03 · J29a · 回收与异常栈复核 | SSH 恢复后只读核对，测试容器、卷、BinderFS 与运行目录均为零。原 SystemServer 抛错点为 AlarmManagerService 第 4598、4652 行。36 次应用查询中 SystemUI 两次 lock_settings 被拒，thermalservice、slice、legacy_permission 以及 Provision 的 activity 已按包成功 | 软件 KeyMint 首次请求报告回滚保护不可用，原 Framework 同名重试导入成功。vold 走原版无 FBE 路径。原系统进程退出时动画运行，退出属性 0。任务峰值 463，内存达 1 GiB，无 OOM 或 PID 限额事件 | SSH 复核第 3 次完成，无遗留，未另启动。应用授权 5/5 暂停 |
| 12:06 · M1-03、08 · macOS 与 NAS 证据 | 独立复核运行记录，timerfd_create(8) 被拒后改用 Handler，r2 第 4652 行未先区分监听器与 PendingIntent。Provision 和权限控制器在原系统进程死亡后报 DeadSystemException。主机单独复测 4 项 Rust 反例和 5 个文件的补丁应用均通过 | 沿用原权限，未增唤醒能力。未修改闹钟或扩展应用查询 | Android 零新增。应用验证 5/5 暂停，待讨论同版备用分发和按包查询 |
| 12:06 · M1-03、08 · macOS 最终回归 | 将 4 项 Rust 对照独立运行，公开套件补入源文件漂移与符号链接反例。lint、锁定清单、debug 和 sanitizers 通过，Python 共 162 项，159 通过、3 项需私有输入跳过，C++ 两项均通过。新增文件检查首次受 shell 变量影响，改用 Python 复核 9 个新增文件及 Git 空白检查通过 | 未运行新的实例。J29a 仍是最后实测，原进程在初始化后退出 | 应用累计 5/5，完整冷启动累计十次未通过、无新增。未改宿主、生产实例和原镜像 |

## J26a 至 J29a 复盘

2026-12-16，NAS 断网分阶段验证。下表汇总当日记录，含一次主动中断。各轮均使用独立临时数据，未增加完整冷启动次数。

| 次数 | 方法 | 结果与停止位置 |
|---|---|---|
| 1 · J26a | 核对应用私有挂载和标签兼容 | 阶段 600 返回。SystemUI 和权限控制器完成挂载，创建进程组时找不到路径。原 SystemServer 在网络统计同步时中止 |
| 2 · J27a | 核对 Binder 查询与订阅、枚举的共用入口 | 发现可能扩大权限，主动中断并回收。未启动 Zygote，计入一次 |
| 3 · J27b | 挂载私有 apps 子组，查询限于已发布服务 | 两个应用进入 Java。TrustManagerService 发送用户 0 空通知时收到异常，原 SystemServer 退出 |
| 4 · J28a | 空通知返回同版拒绝码 6，核验原 init 收尾 | 原 SystemServer 越过通知，在用户 0 首次初始化时调用 `getSecurityLevel` 被拒。SystemUI 和权限控制器分别取得 `trust`、`search` |
| 5 · [J29a](#j29a-启动与回收复核) | 在空白卷核对软件 KeyMint、keystore2 和 vold 的首次初始化 | LockSettingsService 确认成功。原 SystemServer 在闹钟分发时退出，SystemUI 两次查询 `lock_settings` 被拒。开机属性为空 |

**历史记录为 5/5，按当时的规则暂停。** 12:03 复核确认临时资源全部回收。历史完整冷启动十次失败，显示和系统服务前置验证通过后获准的一次仍未执行。

根据[决策 0008](../adr/0008-docker-workflow.md)，旧次数上限已解除。核对有效任务授权及资源范围后，可按[复验思路](blockers.md)继续分阶段验证，累计次数从已有五轮接续。此处仅更新规则，未新增实验。

### NAS 断网闹钟与应用联测

2026-12-16，北京时间。接续五轮应用分阶段验证，完整冷启动另计。仅使用断网、空白临时数据，保留原镜像和宿主配置。

| 时间与任务 | 方法与对照 | 结果和开机位置 | 累计、回收和下一步 |
|---|---|---|---|
| 12:26 · M1-03、08 | NAS 核对 J29a 脚本、系统采样和应用查询三份摘要，复查同版源码 | 系统进程 2580 在 Handler 第 4652 行误用空操作，SystemUI 3793 两次查询被拒。常规路径已有双分支和计数 | 测试资源无残留，新增启动 0 次 |
| 12:27–12:28 · M1-03 | NAS 从校验过的 r2 分片提取编译输入 | 两次准备中止，分别因索引预检多查一份文件、提取器要求计划文件。修正后取得 framework、services 合并包、原版安装包和映射 | 没有编译或启动，沿用只读缓存 |
| 12:28 · M1-08 | macOS 新增按包、UID 变化、共享 UID 和近似名称反例 | 原版 C++ 正例断言失败，限定 SystemUI 直接查询后两项测试通过 | 主机零启动，不代表锁屏类型读取成功 |
| 12:29 · M1-06、08 | NAS 沿用 J29a 构建输入，新增一项 SystemUI 查询 | 服务管理器编译通过，导出和动态依赖一致，SHA-256 `3bd441671ac900219fc3c9ec3214d7bff152383cc625ef119ef3bcd3d8400bbd` | 新增启动 0 次，待与闹钟副本联测 |
| 12:29–12:30 · M1-03、06 | NAS 读取 r2 的两段服务模块构建规则 | 首轮沿用的通用规则尾部截断，Ninja 拒绝。仅取完整变量和规则后成功导出同版 javac、R8 与对齐命令 | 未启动 Android，未改构建图原件 |
| 12:31–12:32 · M1-03 | macOS 增加 [Handler 回归](../../aosp/test_nas_alarm.py)，在 r2 原始文件上核验 [生成器](../../aosp/container17/diagnostic/nas_alarm.py) | 前测缺少模块，实施后两项通过。仅在备用路径锁内复用原分发、重新调度、刷新时钟，避免二次减计数 | 主机零启动，待接收端差分 |
| 12:30–12:33 · M1-03 | NAS 校验 239 个编译输入。按缓存旧分界提取时三项未命中，按两个分片的实际目录补齐 | 全部输入到齐。第一次截取 javac 参数把解包工具的目录选项当成输出，未编译。改用 classpath 之后的选项，分片恢复期间及结束后各做一次对照 | 没有启动 Android，原始缓存未改 |
| 12:33–12:34 · M1-03、08 | NAS 两次 javac 对照，第二次无缺项 | 闹钟 28 个类与同版 javac 产物逐字节一致。只经 jobscheduler 重定位后 25 个类与 services 合并包一致，另 3 个有差异。直接编译锁屏类与最终合并包不同，不能整体替换 | 限定仅换已确认基线一致的 Handler，继续核验诊断方式。零启动 |
| 12:33–12:36 · M1-03、08 | NAS 同版服务合并包，比较原始 R8 和诊断编译 | 首次生成命令把输入也移到了输出目录，R8 拒绝。修正后原版重建包的 63 个条目内容均相同，其中 classes.dex 共 26,535,912 字节逐字节一致。归档整体摘要不同 | 没有启动。保留原安装包摘要，单独核对诊断包 |
| 12:36 · M1-03、08 | 对照原版 Handler，另为一次性副本加入真实接收端和用户 0 读取观测 | 直接重编锁屏服务和重定位分别匹配 0、9 个类，共 15 个。均未使用。只在原类成功读取后的返回指令前观察调用方，javap 核实原权限检查和返回值不变。原 Handler 字节一致，新增探针编译通过 | 仅测试副本，不记录凭据，未启动 Android |
| 12:37–12:38 · M1-03、08 | NAS 比对合并包内每个类，只换已核验 Handler、锁屏读取返回点，另含两个诊断类 | 原版和候选沿用同版 R8 参数与资源，诊断 DEX 26,537,744 字节，非 DEX 条目一致。JAR SHA-256 `2bcfb799d083b0b53ac75fae70c54e20f051a2b5b7f983e67101abcfe7af4b87` | 首次诊断打包通过，编译阶段启动零新增 |
| 12:39–12:40 · M1-03 | macOS JDK 17 从锁定 r2 抽取两版 Handler、常规投递和跟踪器的分发分支，用测试接收端接收 | 首次桩缺日志重载，修复后原版稳定复现空操作异常。新旧常规路径对比正反顺序、取消重复、失效监听器、Activity、广播、服务、下一批与空批均通过 | 仅主机，无 Android 新增，不覆盖真实唤醒锁和跨进程超时 |
| 12:40 · M1-06 · macOS | 锁定清单、公开 lint、debug、sanitizers | Python 164 项中 161 通过、3 项缺私有输入跳过。两套 CTest 各两项通过 | 仅主机，运行中副本另计 |
| 12:42 · J30a · M1-03、06、08 | 同版闹钟和查询副本，确认私有 Framework 卷原目录摘要、精确替换后目录摘要和单文件 | 宿主 I/O 压力高，初始轮询未及时读到 servicemanager.ready。退出期间观察到管理器 PID 245 注册，init 记录已等到就绪，脚本第 631 行失败。未到 Zygote，0 条应用请求 | 应用累计第 6 轮，退出 1，无 OOM，容器、卷、BinderFS、运行目录为零。早于私有子组检查，未单独采到 scope。完整冷启动零新增，改为按实际就绪条件等待 |
| 12:43–12:45 · M1-03、08 | NAS 核对原版重建 JAR 和安装包，JDK 25 编译[空白用户读取观测](../../aosp/container17/diagnostic/nas/ObserveBlankRead.java)。macOS 用公开生成器重建探针源码 | 两包只差一个字节，为 ZIP 内 classes.dex 模式 0644 与 0755。观测 class 和两个探针构建输入与本轮实际输入逐字节一致。独立 [JVM 对照](../../aosp/container17/diagnostic/compare_nas_alarm.py)重跑通过 | 主机零新增，J30b 分开记录 |
| 12:50 · M1-08 · macOS | 对按包身份及精确查询的 C++ 回归单独启用 ASan 和 UBSan | 通过，覆盖 UID 改变、重复和共享 UID、非目标包、近似名、其他受限服务 | 主机零新增 |
| 12:50 · J30b · M1-03、04、05、08 | 延长就绪轮询，18,312 ms 确认。双 Zygote 3509、2703 和原 SystemServer 3817 两次采样间隔 14,559 ms。ART 日志 90 跳过、25 执行，未到严格验收 | 阶段 520 通过，android.perm 线程分配 16 字节时 Java 堆碎片导致 OutOfMemoryError，增长上限 16 MiB，GC 多次将 44 MiB 目标压回 16 MiB。未到 600，未验收两项修复 | 应用第 7 轮，Java 堆首次阻塞。退出 1，开机属性空，任务峰值 374，内存达 1 GiB，cgroup OOM、kill 及 PID 限额事件均 0。容器、卷、BinderFS、私有 cgroup 和运行目录均已回收，完整冷启动零新增 |
| 12:52 · M1-03、08 · macOS | 为真实两路回调和空白用户读取建立证据检查 | 前测缺函数，补入原进程、实时 UID 和精确审计核对后 3 项通过。拒绝漏发、重复、提前、替换 PID 和错包 | 仅主机，不计 Android 启动 |
| 12:54 · M1-03、06 · macOS、NAS | [堆配置读取器](../../aosp/container17/diagnostic/nas_inputs.py)前测缺入口，补入 r2 输入校验、数值和符号链接测试 | 通过。NAS 实际 r2 文件生成六项属性，与 J31a 的应用顺序及取值逐项相同。该轮启用前六项均未设置 | 仅输入对照，联测分开记录 |
| 12:55 · J31a · M1-03、04、05、08 | 应用同版 1 GiB 手机六项 ART 属性。原 SystemServer 2697、双 Zygote 2624、2498 采样间隔 10,236 ms。ART 严格 114 包，90 跳过、25 执行，路径错误 0 | 阶段 600 返回。SystemUI 3923 以 UID 10069 取得 lock_settings，原进程确认成功读取空白类型。用户 0 初始化完成。原进程在 nativeGetUidStat → bpfGetUidStats → BpfMapRO 中 SIGABRT，随后 SystemUI 报 DeadSystemException。Settings 另缺私有安装器目录。未收到探针回调 | 应用第 8 轮。堆问题第 2 轮越过，UID 统计首次中止。退出 1，开机属性空，动画运行，任务峰值 498、内存 896,167,936 字节，无 OOM 或 PID 限额事件。容器、卷、BinderFS、cgroup 及运行目录全部回收 |
| 12:59 · M1-03 · 主机与 NAS r2 增量对照 | BPF 定义确认缺少 netd_shared 目录与单条 UID 未命中不同。JNI 读取错误返回空，TrafficStats 映射为 UNSUPPORTED。保留原调用者校验、正常路径与其他接口 | 新回归先因缺入口失败，补齐后通过。复核 r2 原始 JAR、Ninja 动作、资源和诊断标识通过，候选 SHA-256 `dd98b82af7cbb181410836c532bb02e05bc3d9c8bc7d76b6de1c947b119b8b64` | 仅主机与编译，启动零新增。下一步联测原进程与闹钟、SystemUI |
| 13:02 · M1-06、08 · macOS、r2 源码 | J31a Settings 临时主屏幕在 Zygote 绑定 `/mnt/installer/0` 时失败。同版 MountEmulatedStorage 对安装器分支只绑定，不建目录。增加[空白目录准备](../../aosp/container17/diagnostic/nas/app_mirrors.sh)及挂载条件回归 | 前测缺少目录，修正后语法及挂载条件测试通过。拒绝重复挂载、子树来源、非 tmpfs、已有安装器挂载、只读及缺少 nosuid 或 nodev | 仅主机，未启用 FUSE 或 OBB 数据。J32a 尚未带此改动 |
| 13:04 · M1-08 · 主机与 NAS | J31a SystemUI 八次查询 sensorservice 被拒，r2 SensorManager 重试后仍为空会中止。增加精确查询的正反例 | 初测命中拒绝，补入规则后 C++ 及 ASan、UBSan 通过。NAS 首次增量命令用了绝对输出路径，与原响应文件的相对对象路径不符，断言拦截 | 编译未启动 Android，保留原响应文件及严格匹配，重试使用原图中的相对路径 |
| 13:05 · M1-08 · NAS | 沿用原图的相对输出目录重编管理器 | 三个对象编译和链接成功，动态导出与依赖一致。SHA-256 `93739c5aec8988a4bfdafdfdd15e89836087d28a589a99dc12453236a8a931cb` | 编译无启动，留待后续断网副本核验 SystemUI 对已发布 sensorservice 的查询 |
| 13:06 · M1-03、06、08 · macOS | 再跑锁定清单、JDK 17 同版闹钟差分与离线策略回归 | 原版空操作崩溃可复现，修正后差分通过，离线回归 25 项通过，工作区和暂存区差异格式通过 | 仅主机。与正在进行的分阶段启动分开计数 |
| 13:00–13:07 · J32a · M1-03、04、05、08 | UID 统计诊断首次联测。原 SystemServer 2747、双 Zygote 2668、2541 同轮采样间隔 10,703 ms。ART 严格 114 包、90 跳过、25 执行，路径错误 0 | 阶段 600 后 SystemUI 3944、UID 10069 成功读空白锁屏类型。24 次 UID 统计返回不可用。原进程排入两项闹钟，监听器实收 1750 ms。MemInfoReader 查询内核配置触发原生断言，进程在广播期限前退出，替换 PID 4509 不计。Settings 缺目录，SystemUI 的 sensorservice 查询被拒 28 次，权限控制器缺 SafetyCenterManager | 第 9 轮，UID 统计第 2 轮越过，内核配置首次中止。退出 1，开机属性空、动画运行，峰值 490 个任务、1 GiB，OOM、kill 和 PID 限额事件为零。容器、卷、BinderFS、私有 cgroup、运行目录均回收。核对 r2 内存统计调用链 |
| 13:09–13:11 · M1-03、06 · macOS、NAS | AppProfiler → MemInfoReader → Debug.isVmapStack，容器 `/proc/config.gz` 缺失。核对当前内核同名配置唯一的 CONFIG_VMAP_STACK=y。主机前测缺入口，新增[单项读取器](../../aosp/container17/diagnostic/nas_vmap.py)和显式运行库选项 | 原生正反例通过。配置存在时服从原逻辑，缺失且匹配诊断实例才接受实测值，拒绝不明身份、非法值和其他错误。原 Zygote 副本源码不变。链接比对 1,850 个导出、106 项依赖与 SONAME 相同，候选 `43f10260474157dcb654ef73d9e22adfb24d1293adb9f3f09bad2c6634ce0845` | 编译及主机零启动。仅传入该位，不映射宿主配置文件，不处理其他内核配置读取 |
| 13:11 · M1-08 · macOS、NAS | J32a 权限控制器的 SafetyCenterReceiver 取得 SafetyCenterManager 失败，复核服务启动与查询拒绝。仅给该包增加已发布 safety_center 的直接查询 | 预期先失败，修订后 C++ 及 ASan、UBSan 通过。增量链接导出与依赖一致，含 SystemUI 的 sensorservice 精确查询。管理器 `0615c1fc2e63e83aeb23abd73def5d8e8809f3ca6a6ed530f404ff7eeeae908e` | 编译零启动，尚待联测 |
| 13:13 · M1-03、06 · macOS | 从诊断生成器取 r2 的 isVmapStack 判断片段，用可控原生读取和属性替身执行 | 单项解析及原生片段 ASan、UBSan 通过。覆盖原生开启与关闭优先、缺文件时实测两值、非目标 UID、缺少隔离属性、权限和 I/O 错误 | 仅主机零新增，J33a 另计 |
| 13:12–13:14 · J33a · M1-03、04、06、08 | 重用本轮私有准备容器后先回收再启动 Android。原 SystemServer 2737、双 Zygote 2671、2558 采样间隔 10,766 ms。阶段 600 返回，ART 采到 115 条。传入当前内核实测位后命中缺文件诊断，24 次 UID 统计按不可用返回 | Settings 4200 越过挂载，权限控制器取得 safety_center。原 SystemUI 3931 成功读取空白类型且取得 sensorservice，媒体路由查询被拒，registerClientAsUser 空引用，替换为 4125。两只闹钟排入后 197 ms 原系统进程创建线程失败，Settings、权限控制器也报 pthread_create 失败 | 第 10 轮。内核配置第 2 轮越过，PID 限额事件 3 次，设置上限 512、峰值读数 516，内存峰值 1,049,931,776 字节，无 cgroup OOM 或 kill。退出 1，开机属性空，动画运行。容器、卷、BinderFS、私有 cgroup、运行目录均回收。限制软件渲染线程，核验 media_router 查询 |
| 13:15–13:16 · M1-05、06、08 · macOS、NAS | J33a 严格 ART 检查因原 SystemServer 致命异常失败。90 跳过、25 执行、路径错误 0 仅是原始观测。按注册日志及 MediaRouter 失败栈增加 SystemUI 专用 media_router 查询 | 前测拒绝，修订后 ASan、UBSan 和增量链接通过，管理器 `6d7df07514ef7dd4f60438510c7a6ca32bd210027504908ee970bd02e694a18f`。r2 的 SwiftConfig 默认按在线 CPU 数最多设 16 个工作线程，J32a 的 SurfaceFlinger、动画进程一度分别 53、39 线程 | 仅主机与编译零启动。SwiftShader 原版解析器对照首测日志桩的 abort 名称冲突，限定全局符号后 ASan、UBSan 通过。缺省解析值 0，显式配置 2。下一轮核对实际线程数 |
| 13:17–13:19 · J34a · M1-03、04、05、06、08 | 核对只读 SwiftShader 配置和 CPU、内存、PID 配额。双 Zygote 2667、2547，原 SystemServer 2734 采样间隔 10,429 ms。ART 当时严格通过 114 包、90 跳过、25 执行、路径错误 0。Zygote 前 SurfaceFlinger、动画线程为 36、25，J32a 应用期曾为 53、39，采样阶段不同 | 阶段 600 后原 SystemUI 3981 成功读取锁屏类型、取得 media_router。Launcher3 4193 为 Quickstep 首次出现，未确认桌面。SystemUI 创建 wifiStatusTrackerFactory 依赖时空引用，network_score 查询被拒。替换进程 4269。探针排入 264 ms 后原系统进程在线程创建时报错 | 第 11 轮，应用期 PID 限额连续第 2 轮，3 次事件，峰值读数 518，内存峰值 1 GiB，未发生 OOM 或 kill。退出 1，开机属性空，动画运行。容器、卷、BinderFS、私有 cgroup 和运行目录已回收。核对映射和线程来源 |
| 13:21–13:22 · M1-06、08 · NAS 与 macOS | J34a 原 SystemUI 栈的 R8 映射标识与 r2 匹配。第 302 行对应 NetworkScoreManager，WifiStatusTrackerFactory 构造函数还要求 ConnectivityManager。Launcher3 四次查询 sensorservice 被拒 | 仅 SystemUI 增加已发布 network_score、connectivity 的查询，另给 Launcher3 增加 sensorservice。前测拒绝，修订后 ASan、UBSan 和增量链接通过，管理器 `525db49160c46a555fe0e0214aca89e45909ec755b58929f27f3047084136d63`。保持网络命名空间断网，其他包与 netd、netstats 等仍拒绝 | 编译零启动。r2 ART 并行 GC 及 Kotlin 协程默认按系统 CPU 数选线程。下一轮按配额设置并行 GC 辅助线程 1、协程核心线程 2 |
| 13:23 · M1-06 · macOS | 锁定清单、公开 lint、debug、sanitizers、工作区和暂存区差异检查 | Python 170 项中 167 通过、3 项缺私有输入跳过，两套 CTest 各 2 项通过。差异格式检查通过 | 主机零启动，Android 联测另计 |
| 13:23–13:25 · J35a · M1-03、04、05、08 | 双 Zygote 2630、2551，原 SystemServer 2690 采样间隔 10,407 ms。回读 ART 和协程线程参数，阶段 600 返回。ART 观察到 90 跳过、24 执行，未进入严格检查 | 原 SystemUI 3695 成功读取锁屏类型并取得传感器与媒体路由服务。原进程读取实测 VMAP_STACK 后在 libmeminfo 的 ReadProcessGpuUsageKb 构造 BpfMapRO 时中止。未到网络评分查询及探针排入，Settings 的 DeadSystemException 随后发生 | 第 12 轮，GPU 内存读表首次中止。峰值 482 个任务、644,194,304 字节，PID 限额、OOM 与 kill 事件 0，观察期短。退出 1，开机属性空，动画运行。容器、卷、BinderFS、私有 cgroup 和运行目录已回收 |
| 13:26–13:27 · M1-03、06 · 主机与 NAS | r2 的 libmeminfo 在表无法打开时应报告不可用，JNI 保留初值 -1。新入口前测缺函数。第一次私有构建脚本替换命令转义失败，未生成库 | 换成逐项断言的生成器后成功。ASan、UBSan 验证缺表返回 -1、真实表走原读取、权限错误不降级、非目标 UID 和渲染后端保持原逻辑。增量链接 1,850 个导出、106 项动态依赖与 SONAME 一致，SHA-256 `fc7281e140db670c5f1c5cdff60140cb280ae7abf105edcf5aa361179254071e` | 仅主机和编译，无 Android 新启动。核验真实读取和后续事件 |
| 13:28–13:30 · J36a · M1-03、04、06、08 | 新运行库核对通过。原 SystemServer 2692、双 Zygote 2632、2554 间隔 10,160 ms。阶段 600 返回，采到 ART 115 条，未到严格校验。未观察到 GPU 缺表分支调用 | 原 SystemUI 3651 完成锁屏读取，取得 network_score。查询 contextual_mode 被拒，ZenModeControllerImpl 读取勿扰模式时空引用。启动线程池 16 个线程，瞬时采样系统进程 191、SystemUI 52。两只闹钟排入 417 ms 后原系统进程无法创建线程，Launcher3 3933 同样失败 | 第 13 轮，触发 PID 限额的应用测试累计 3 轮，本轮 5 次事件，峰值 512、670,490,624 字节，OOM 与 kill 事件 0。退出 1，开机属性空，动画运行。容器、卷、BinderFS、私有 cgroup 和运行目录均已回收。核对 CPU 可见范围与勿扰模式服务 |
| 13:31 · M1-06、08 · 主机与 NAS | 对照 ActivityManagerService 第 3642 行，connectivity 随应用绑定传入，J36a 无直接查询。撤下 J35a 增加的该项直接查询，改为只给 SystemUI 查询已发布 contextual_mode | 新增用例初测拒绝，调整后应用策略 ASan、UBSan 和增量链接通过。管理器 `cd65cdd09d120974879ac04b14a109079d10f5ae5e5f357e5277ae03ddcdacaa`。确认 SystemServerInitThreadPool 依赖系统处理器数，J34a 至 J36a 均为 16 | 编译与源码对照，启动零新增。仅在测试副本中把调度、cgroup 与只读 CPU 列表对齐，再核实实际线程数 |
| 13:32–13:33 · J37a · M1-06 | 对齐两核可见范围，预置 SystemUI 勿扰模式查询。KeyMint 在 vdc 调用后确认 earlyBootEnded，模块摘要记录存在，未采到同一 HAL 启动时的补丁级别日志 | 第 921 行 vendor_patchlevel 核验失败，无证据判定补丁级别不符。未到运行时 CPU 复核及 Zygote，无应用查询，未验证本轮修复 | 第 14 轮，退出 1，开机属性空，OOM、kill、任务限额事件均 0。容器、卷、BinderFS、私有 cgroup 和运行目录均回收。核对日志服务就绪时序，保持原值与原摘要要求 |
| 13:34–13:37 · J37b · M1-03 至 09 | KeyMint 前等待 logd 就绪，补丁级别与 40 模块摘要通过。CPU 配额、实际调度和只读列表均为两核，初始化线程池 2。原 SystemServer 2780、双 Zygote 2741、2664 采样间隔 9,618 ms。GPU 缺表命中 3 次 | **首次在分阶段副本实读自然开机属性 1**。原进程监听器和广播各一次，1701、3606 ms。阶段 1000 返回，开机动画停止，退出属性 1。相隔 9,202 ms 两次开机采样原进程仍在。SystemUI 3370 成功读取空白锁屏类型，剪贴板服务查询被拒后反复退出。Launcher3 PID 变化，前台是 Settings 的 FallbackHome。ART 仅收齐 94 条，严格检查失败 | 第 15 轮，退出 1。任务峰值 503、内存 889,737,216 字节，PID 限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、运行目录均回收，宿主 CPU 列表未变。不是完整冷启动，未通过桌面验收。核对系统应用依赖与日志丢失 |
| 13:41–13:42 · M1-08 · 主机与 NAS | J37b 的 Launcher3 在 GraphicBufferMapper 中止，同进程的默认分配器声明查询被拒。对照 r2 Gralloc5、IServiceManager 和 ServiceManager。仅 SystemUI 增加已发布 clipboard 的查询。按实时包身份允许 SystemUI、Launcher3 查询默认分配器和 minigbm 的声明，以及后者的 APEX 元数据 | 新增用例前测缺两个入口。调整后 26 项离线测试、应用策略 ASan 和 UBSan 通过，未改订阅、列举与真实声明结果。增量链接管理器 `b1a8a791987aebf5dcdcdba147bd6ea622de0cc32149cc29dc42c86d343a3614` | 编译与对照，启动零新增。实测图形声明和应用存活，复核 ART 与 DNS 记录 |
| 13:43–13:45 · J38a · M1-03 至 08 | 原 SystemServer 2835、双 Zygote 2797、2713 早期间隔 9,587 ms。原 SystemUI 3408 通过锁屏读取和 clipboard 查询，与 Launcher3 3669 均取得分配器和 mapper 声明查询权限，mapper 的 APEX 查询通过。R8 第 673 行指向 NearbyManager，最后一项 nearby 查询被拒，SystemUI 反复退出。监听器实收 1706 ms，未采到广播 | 主和系统缓冲区从 256 KiB 增到 4 MiB，仍只记录 91 条 ART。显示服务启动行核验失败。DNS 启动行从 1 条变为 0，PID 和启动时刻保持原值。退出诊断调用 dumpsys alarm 后，原系统进程在 getNextAlarm 原生读取中崩溃，观察到替换进程 4832。复核 J37b 也有同一原生崩溃，发生在两次开机采样后，撤回对采样之后存活的推断 | 第 16 轮，退出 1，开机属性空、动画运行。PID 限额事件 3 次，触发累计 4 轮。回收期观测峰值 516、871,346,176 字节，采样 OOM 与 kill 事件 0。容器、卷、BinderFS、私有 cgroup 和运行目录均回收。需修正无驱动状态输出、启动日志留存与 nearby 查询 |
| 13:47–13:50 · M1-03、05、08 · 主机与 NAS | 同版 JNI 直接解引用无驱动的空指针。给状态输出增加驱动判断，保留正常内核读取。新增测试前测缺函数，修复后 4 项通过。R8 第 673 行和注册日志核实 nearby 依赖，SystemUI 单项查询前测失败，修正后 ASan、UBSan 通过 | 原外部类重编后发现 Flags 类名尚未重定位。按同版合并包精确重定位一处，原外部类与 Handler 均逐字节一致。首次 R8 命令的路径空格解析失败，改用同一输入的无空格路径后链接通过。服务包 `779dca8af1d3afed3f2f00225fcd4d865026a9fc48d5785f56282eafd448082d`，管理器 `9d9b2f438dd6646d424a75dd7b6ab9ea1f91f5f9ffdfe0cb4df227be446d618b` | 构建与对照，启动零新增。测试无驱动时读取闹钟状态，观察原进程、日志和应用 |
| 13:51 · M1-03 · 主机差分 | 从锁定 r2 外部类中提取驱动读取和修改后分支，JDK 17 分别模拟有驱动、无驱动 | 原分支无驱动时仍调用接口，修改后零次并报告不可用。有驱动时调用顺序和输出与原文一致。原分发空指针、两类回调、取消、失效监听器和后续调度对照通过 | 主机验证，启动零新增，不代表真实内核驱动或线上唤醒 |
| 13:52–13:53 · M1-03、06、08 · 主机回归 | 锁定清单、项目 lint、原生 sanitizers 预设、统计分支 ASan 与 UBSan、两份 Git 差异检查 | Python 173 项中 170 项通过，3 项因缺少私有库与 EGL 输入跳过。原生预设 2 项通过，VMAP_STACK 和 GPU 统计 3 项通过 | 主机对照，启动零新增。未测真实内核闹钟、文件级加密、持久化和完整冷启动 |
| 13:51–13:55 · J39a · M1-03 至 08 | 服务包、应用查询核对通过。临时日志改用私有管道独立落盘，logd 在两核内 nice 为 -4。DNS 启动记录保持 1 条，PID 与启动时刻未变。ART 严格检查 114 包 115 条，90 跳过、25 执行。原 SystemServer 2974，双 Zygote 2908、2772 间隔 9,968 ms。监听器和广播各一次，1701、3602 ms。阶段 1000、APEX 开机通知、开机属性 1、动画停止。两次闹钟状态读取后原进程仍在 | SystemUI 3789 已取得 nearby，R8 第 1068 行与同 PID 查询核实缺 safety_center，重启。Launcher3 3978 也更换 PID。用户 0 首次初始化后，在开机属性为 1 时原系统进程的空白用户解锁请求被服务端拒绝，停于 RUNNING_LOCKED，前台仍是 FallbackHome。lmkd 开机后身份检查第 1143 行失败 | 第 17 轮，退出 1。任务峰值 505、内存达到 1 GiB，PID 限额、OOM、kill 事件 0。管道与读取进程、容器、卷、BinderFS、私有 cgroup 和运行目录已回收。复查 lmkd 及正常的首次解锁时序，补齐 SystemUI 查询 |
| 13:56–13:59 · M1-03、06、08 · 主机与 NAS | r2 的 ActivityManagerService 第 6428 至 6434 行先写入两个开机属性，再调用 onBootComplete。仅本次空白用户会话按实际阶段检查两者。lmkd 的 --boot_completed 客户端请求初始化缺失的 BPF 内存事件，进程持续等待，原 PID 与临时客户端并存。新增可选 PSI 配置。SystemUI 安全中心查询限定精确服务名 | 前测三项失败，调整后 Rust 5 项、策略 ASan 与 UBSan、两版 lmkd.rc 摘要对照通过。首次编译检查发现私有补丁空行格差，确认仅空行变化后改用仓库精确副本，重新链接导出与 14 项依赖一致。keystore2 `41370add1162005c334721f51a6c8597332b6def8e2ad5bebf37f5498fd22619`，管理器 `e70dac239e3e89a513ac2389307bbc84cec0d52c4c3e7548ab58453b06024403` | 编译与对照，启动零新增。保持原系统进程、空白数据、真实操作结果与 PSI 监控要求，未写入开机或 BPF 完成属性 |
| 14:00–14:03 · J40a · M1-03 至 08 | 双 Zygote 2960、2819 与原 SystemServer 3026 间隔 10,006 ms。ART 严格检查 114 包 115 条，90 跳过、25 执行。监听器和广播实收 1702、3602 ms。阶段 1000 返回并收到 APEX 通知，两个开机属性均为 1。原 lmkd 1355 仍唯一且运行。空白用户首次初始化和后续操作返回成功 | 用户 0 仍处于 RUNNING_LOCKED。vold 准备 /data/system_ce/0 时设置文件创建上下文失败，原生用户数据重试仍失败，恢复服务未启用，原系统进程退出。仅涉及一次性 tmpfs。回收时动画重新运行。SystemUI 3714 和 Launcher3 3962 在原进程记录中各启动一次，未证实安全中心实际查询及持续存活 | 第 18 轮，退出 1。峰值 512 个任务、1 GiB，采样 PID 限额、OOM 与 kill 事件均 0。临时容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。核对无 SELinux 测试卷的目录准备条件，保持恢复与设备写入关闭 |
| 14:05–14:09 · M1-03、06 · 主机与 NAS | r2 的 Utils 与 vold_prepare_subdirs 均先设置标签，预建目录不能规避内核不支持。核验原始代码、40 模块、编译图、两个链接响应文件和原始程序。严格限定临时无加密用户 0 的指定目录，只在内核不含 SELinux 时省去目录标签操作，保留真实创建、属主、权限、ACL 和错误处理 | 初测缺模块，调整后 3 项测试通过。仅重编本轮两处变更。vold 的 6 个导出、30 项依赖和子目录程序的 2 个导出、9 项依赖与原版一致。摘要分别为 `040d2f79ba232a6a203dd4cf40c5456507781c00870740223ef16ae4e692f511`、`8c2aac21ca78bd8dfa4c801700f23bd68d6776c9c98222942be9a386870e6169` | 编译与主机对照，启动零新增。保留原镜像，测试前复查原程序摘要和空白卷 |
| 14:11 · M1-03 · 主机 | 对照 r2 两个目录准备入口和精确路径。用 ASan、UBSan 检查 128 种运行条件组合，拒绝其他用户、DE、非清单 APEX 与近似名称 | 三项通过；主机覆盖目录筛选和生成边界，未执行 Android 标签与 ACL 系统调用 | 启动零新增，待核验实际卷 |
| 14:11–14:12 · M1-03、06、08 · 主机回归 | 新增临时目录与 PSI 参数后重跑锁定清单、项目 lint、原生 sanitizers 和两份 Git 差异检查 | Python 176 项，173 项通过，缺私有输入跳过 3 项。原生 sanitizers 预设 2 项通过 | 仅主机验证，无新增 Android 启动 |
| 14:11–14:14 · J41a · M1-03 至 08 | 另在未启动的只读镜像副本核对两项原程序摘要。原 SystemServer 3074、双 Zygote 3015、2903 采样间隔 9,871 ms。监听器、广播实收 1702、3603 ms，阶段 1000 与 APEX 通知通过。两个开机属性均为 1，原 lmkd 1444 仍在。ART 88 跳过、25 执行，缺少两条，严格失败 | 实测 /data/system_ce/0 已通过。r2 在目标不存在时先创建 /data/vendor_ce/0.new，再重命名，精确清单没有匹配临时名称。vold 返回错误，系统进程重试后退出，被 4666 替换，动画重新运行。SystemUI 3715 与 Launcher3 3949 已启动，用户 0 未解锁，未触发桌面截图 | 第 19 轮，退出 1。峰值 508 个任务、1 GiB，PID 限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。核对 r2 原子创建流程，另评估公共标签处理边界 |
| 14:15 · M1-03 · 主机与 NAS | r2 FsCrypt.cpp 第 398–434 行在目录不存在时先 prepare_dir 再重命名。根据本次已核验布局，仅将 vendor_ce 与 media 的用户 0 临时目录加入现有精确清单 | 前测拒绝，修改后 ASan、UBSan 三项通过，生成头文件仅多两行。两处源文件不变，重链后的导出和依赖与原版一致 | 无新增启动。保持原生创建、重命名与 ACL，检查临时名称消失与最终模式。全局 libselinux 和 libbinder 未修改 |
| 14:16–14:18 · J41b · M1-03 至 08 | 精确临时路径适配通过原目录准备，首次观察 RUNNING_UNLOCKING、USER_UNLOCKED 广播和 FallbackHome 解析真实 HOME，尚未采齐最终状态。原 SystemServer 2902、双 Zygote 2862、2772 间隔 9,469 ms。ART 严格检查 114 包 115 条。监听器、广播实收 1701、3604 ms，阶段 1000 和 APEX 通知通过 | 原 SystemUI 3476 仅观察到一次启动，锁屏、剪贴板及 nearby 查询通过。Launcher3 3743 首次进入 QuickstepLauncher，AppWidgetManager 为空，共观察四次启动。原系统进程处理崩溃时创建线程失败，替换 PID 4667。未采到桌面和开机后完整身份 | 第 20 轮，退出 1。任务峰值读数 517，限额事件 2 次，触发累计 5 轮。内存 860,946,432 字节，OOM、kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。核对同版 app_widgets 特性、服务发布与线程数 |
| 14:21–14:25 · M1-08 · 主机与 NAS | r2 AppWidgetService 在 onStart 发布服务，应用与平台注册规则已有 appwidget。只读原镜像的 system 权限目录缺小部件声明。新增原版声明的按需提取测试 | 新参数前测报 TypeError，修改后默认不引入，通过合法副本、缺失、不同摘要和符号链接检查。运行副本复核原 XML 摘要 | 无新增启动，原镜像目录检查与 J42a 共用未启动副本。保持按包查询范围和 PID 限额 |
| 14:21–14:25 · J42a · M1-03 至 09 | 只读挂入同版 app_widgets 声明，原 SystemServer 3038 启动服务，SystemUI 3903 与 Launcher3 4105 均获取句柄。双 Zygote 2978、2853 和原系统进程早期采样间隔 10,974 ms。ART 114 包 115 条完整。两路实收 1701、3603 ms，阶段 1000 返回，APEX 通知和两个开机属性通过 | 原进程期间首次日志与 dumpsys user 均确认用户 0 为 RUNNING_UNLOCKED。mFocusedApp 为 QuickstepLauncher，但 mCurrentFocus 为空，未取图。Launcher3 取 role 被拒，SystemUI 取得 safety_center 后取 statsmanager 被拒，分别启动 3 和 2 次。原进程处理崩溃时无法创建线程，替换为 4737 | 第 21 轮，退出 1，任务峰值 512，限额事件 3 次，触发累计 6 轮。内存峰值 1 GiB，OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。核验两项服务的发布、查询范围与重复启动 |
| 14:26–14:27 · M1-08 · 主机与 NAS | r2 的 NotificationMemoryMonitor.start 通过 StatsManager 注册回调，StatsCompanion 发布 statsmanager。Launcher3 的 SearchRoleApi.kt 第 96 行查询角色。仅向两个已核实包各增加一项已发布服务查询 | 策略前测拒绝，ASan、UBSan 新查询及近似名称、跨包和共享 UID 等反例通过。服务管理器增量构建通过，动态依赖与导出保持一致 | 无新增启动。保留同一 PID 的查询与服务归属检查 |
| 14:27–14:30 · J42b · M1-03 至 09 | 原 SystemServer 2979、双 Zygote 2921、2809 早期采样间隔 9,402 ms。两路实收 1701、3601 ms，阶段 1000、APEX 通知、两个开机属性通过。用户 0 记录到 RUNNING_UNLOCKED。ART 88 跳过、25 执行，缺两条严格失败 | Launcher3 3883 已获取 role，同一 SearchRoleApi 第 96 行调用空 SearchManager。再次启动 4268 及原系统进程报告无法创建线程，替换系统进程 4642。SystemUI 3675 只记录一次启动，未证实 statsmanager，未取得桌面 | 第 22 轮，退出 1，峰值 512 个任务、1 GiB。限额事件 3 次，触发累计 7 轮。OOM、kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。核验搜索服务及线程分布 |
| 14:30–14:31 · M1-08 · 主机与 NAS | 同版 SearchRoleApi 第 96 行按短路条件同时依赖 RoleManager 和 SearchManager。J42b 两个 Launcher3 PID 均拒绝 search，权限控制器取得服务。旧测试明确预期拒绝 Launcher3 | 新断言与旧预期分别在修改前后失败。按真实调用调整唯一冲突项，新增相近服务与其他包反例。ASan、UBSan 及重链的导出和依赖检查通过 | 无新增启动。首版脚本生成因重复日志文件名计数断言停止，核对四处引用后重新生成，移除冗余单进程日志读取者，保留原始全量和跨包日志 |
| 14:31–14:34 · J43a · M1-03 至 09 | 原 SystemServer 2918、双 Zygote 2880、2794 早期间隔 9,555 ms。两路实收 1702、3605 ms，阶段 1000、APEX 通知和两个完成属性通过，动画停止。原系统进程两次读取闹钟状态后未更换。原 lmkd 1330 两次查询返回 0。实读用户 0 为 RUNNING_UNLOCKED，但末次转换日志缺失，脚本在此失败。ART 缺两条 | Launcher3 3761 取得 search 后因线程不足退出，后续进程缺 device_policy。SystemUI 3468 获取 statsmanager 后，DataSaverControllerImpl 查询 netpolicy 被拒。分别启动 8 和 5 次。QuickstepLauncher 曾为 ResumedActivity，但窗口焦点为空，720×1280 截图全黑 | 第 23 轮，退出 1。任务峰值读数 513，限额事件 3 次，触发累计 8 轮。内存 918,556,672 字节，OOM、kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道和运行目录全部回收。检查两个查询和空白卷上的系统后台缓存策略 |
| 14:34–14:36 · M1-08 · 主机与 NAS | r2 DataSaverControllerImpl 第 53 行注册监听，StringCache.kt 第 179 行强制取得设备策略。只给原 SystemUI 查询 netpolicy、Launcher3 查询 device_policy。按真实依赖修订此前全拒绝 netpolicy 的测试 | 修改前拒绝，ASan 和 UBSan 复测通过。保留其他应用、共享 UID、相近名称、网络管理和 DNS 等拒绝检查。重链后导出、依赖一致 | 无新增启动。查阅 ActivityManagerConstants 与 OomAdjuster 第 1585–1595 行，核验解锁后缓存回收窗口 |
| 14:36–14:37 · M1-03、06、08 · 主机回归 | 清单锁校验、项目 lint、原生 sanitizers 预设、JDK 17 闹钟原版差分、Rust 首次用户、应用查询策略、vold 与统计分支的 ASan 和 UBSan、工作区和暂存区差异检查 | Python 177 项，174 项通过，缺私有输入跳过 3 项。原生 2 项、Rust 5 项、vold 与统计各 3 项通过。闹钟原版复现空指针，修改后分发与驱动有无的差分检查通过，策略检查通过 | 无新增启动，临时测试目录已回收。J41a、J42b 和 J43a 缺少的 ART 包不同，保留完整性失败 |
| 14:36–14:39 · J44a · M1-03 至 09 | 测试卷 DeviceConfig 回读缓存上限 1，解锁后等待 0，解锁前仍保护缓存。系统按空进程回收 Provision、Settings、KeyChain。原 SystemServer 2969、双 Zygote 2917、2805 早期间隔 9,575 ms，开机后再测 10 秒身份不变。两路实收 1702、3602 ms，阶段 1000、APEX、开机属性、动画停止、用户 0 实读解锁通过。appwidget 功能枚举、只读挂载及服务归属通过 | ART 89 跳过、25 执行，缺一条。原进程至网络服务启动前后，liblog 45 条计数合计丢弃 422 条，首次合成密码成功日志缺失。原 SystemUI 3632 取得 netpolicy、statsmanager，缺 vpn_management，共 5 次启动。Launcher3 3851 缺数据库目录，替换进程 4359 获得 device_policy，持续 10 秒但没有窗口焦点 | 第 24 轮，退出 1，任务峰值 506，限额事件 0，触发累计 8 轮。内存峰值读数 1,073,745,920 字节，OOM、kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道和运行目录均回收。核查用户 0 应用目录是否被替换、系统界面查询与日志丢失 |
| 14:40–14:45 · M1-03、08 · 主机与 NAS | r2 的 AppDataHelper 第 245–254 行在创建错误后销毁并重建目录。J44a 解锁时 installd 读取 Launcher3 既有 CE 目录标签返回 ENODATA。只对原系统进程、无 SELinux 空白测试卷、用户 0 的精确目录和唯一包身份验证该错误。SystemUI 对 vpn_management 的查询单独核验 | 从同版缓存还原原程序、编译图和依赖，重链后 installd 导出 3 项和依赖 15 项一致。主机 ASan、UBSan 三项含 256 种条件组合与 UID 范围，NAS 原始源码对照 1 项通过。VPN 管理查询前测拒绝，定向授权后跨包反例通过 | 无新增启动。未改全局库。只读文件副本和测试目录独立，保留原始摘要和原生错误。另在测试实例将 logd 的 nice 由 -4 调至 -12 对照丢失率 |
| 14:45–14:47 · J45a · M1-03 至 09 | 原 SystemServer 2990、双 Zygote 2931、2804 早期间隔 10,074 ms。解锁前采到 Launcher3 原目录，属主 10070，模式 0700。日志服务 nice 为 -12，事件计数 24 条合计丢弃 219。ART 90 跳过、25 执行，未到严格核验 | SystemUI 3734 有服务查询，Launcher3 3958 启动。只实收监听器 1701 ms，随后日志终止，第二次命名空间核验失败，原系统进程未存活。未到缓存设置、解锁或目录对照，无法判断变更效果 | 第 25 轮，退出 1，任务峰值 512、限额事件 2 次，触发累计 9 轮。内存峰值 1 GiB，OOM、kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道和运行目录均回收。将缓存设置移到应用启动前，减少峰值期间的额外进程 |
| 14:46–14:49 · M1-03、08 · 主机与 NAS | 独立测试补充唯一包和共享 UID 反例，使用终版测试文件重跑 ASan、UBSan 和 NAS 封存源码差分 | 三项主机检查和一项真实 r2 源码检查通过。只变化现有目录标签预读，保留失败记录、原错误分支、后读与其他调用 | 零新增启动，测试临时目录已回收。复验解锁前后原目录与数据库属主 |
| 14:49–14:52 · J45b · M1-03 至 09 | 首次优化期间提前读回缓存设置，增加解锁前回收空进程，错开额外检查。原 SystemServer 3309、双 Zygote 3075、2789 早期间隔 14,290 ms。两路实收 1705、3606 ms，阶段 1000、APEX 通知、开机属性、动画停止和用户实读解锁通过。ART 观察 115 条，严格核验未运行。liblog 计数 103 | SystemUI 4176 获得 vpn_management、statsmanager 和 netpolicy，Launcher3 4356 获得 device_policy。各启动一次，退出诊断后原 PID 仍在。解锁前后数据目录同设备同 inode，数据库属主 10070。QuickstepLauncher 为 ResumedActivity，实际焦点 NotificationShade，截图全黑。开机后 composer 检查返回 2，第二轮启动时刻采样未完成 | 第 26 轮，退出 2。峰值 488 个任务、1 GiB，限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录回收。复核合成器、屏幕与锁屏状态，补测持续身份 |
| 14:54–14:58 · M1-08、09 · NAS 与主机 | J45b 的 render_probe 在完成属性非空时直接返回 2，尚未发起合成器事务。显示在无操作 10,002 ms 后按窗口策略熄屏。新模式要求两个开机属性、动画停止和退出、诊断产品与空白副本，复用原两项 ping 与接口描述，只读无绘图 | 首次按产品目录恢复 Vulkan 库未找到，转用同版编译中间库，三项摘要均与原镜像一致。仅重链诊断探针，保留原始开机前二进制。独立核对新旧模式的错误阶段拒绝 | 无新增启动。保留私有测试产物，开机后检查电源、空白锁屏、正常唤醒及上滑。未写入完成属性 |
| 14:59–15:00 · M1-03、05、08 · NAS 离线复核 | 复核 J45b 原始脚本和闹钟检查器摘要，直接用同轮原进程完整记录和应用查询记录重放原始严格检查。首次读取脚本的换行转义错误，修正后重新校验摘要再执行 | ART 计划 114 包，实收 114 包 115 条，90 跳过、25 执行，时序与错误检查通过。原 SystemUI 锁屏读取与两路回调 1705、3606 ms 通过 | 零新增启动，未变更 J45b 现场退出 2 的判定。开机后身份和焦点仍待同轮验证 |
| 14:58–15:02 · J46a · M1-03 至 09 | 开机后只读合成器探针两次通过，错误阶段拒绝。原 SystemServer 3077、双 Zygote 3005、2836 早期间隔 10,481 ms，15:00:54 和 15:01:04 包含 SystemUI 3861、Launcher3 4046 的五个 PID 和启动时刻相同。ART 严格通过 114 包 115 条，90 跳过、25 执行。监听器 1728 ms、广播 3603 ms 各实收一次，复核间隔 9516 ms。用户 0 状态转换、实读解锁、目录编号、模式与属主、APEX 通知和两个完成属性均通过，动画自然停止 | 空白锁屏因无操作熄屏。正常唤醒后上滑，桌面窗口获得焦点，QuickstepLauncher 在前台。相隔至少 9 秒两次截图可辨识，原应用各启动一次，可见状态栏、壁纸、图标和搜索框。锁屏有存储空间不足提示。原 lmkd 1346 三次回应 0，系统进程在闹钟状态读取及退出采样后未替换。另有非目标进程启动失败、网络管理报错及 liblog 丢弃计数 278 | 第 27 轮，分阶段首次退出 0。峰值 487 个任务、1 GiB，限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道与运行目录均回收。尚未验证完整冷启动、已知图层像素、控制台点击及键盘。保留其他进程异常，复核统一启动前置 |
| 15:03–15:05 · M1-03、08、09 · 主机与同轮证据 | 回看 J46a 三张空白副本截图，核对锁屏、桌面、九秒后窗口和原进程。独立用合成属性和调用替身执行原 render_probe 入口。对照 AndroidRuntime 的独立 PID、原系统进程服务名和时序 | 锁屏有存储空间不足提示，两张桌面均有壁纸、状态栏、应用图标和搜索框。ASan、UBSan 三项通过，错误阶段、非诊断设备、错误身份均拒绝。另有 17 个非目标进程 PID 在 attachApplication 时空引用，网络管理服务就绪失败 | 无新增启动。没有开放其他包权限，保留独立问题。私有记录与截图不入库 |
| 15:06 · M1-03 至 09 · 主机回归 | 核对同版清单、项目 lint、原生 sanitizers 预设、工作区和暂存区差异，复核新探针、用户目录和矩阵计数 | Python 181 项，178 项通过，3 项因缺私有输入跳过。原生 2 项通过。独立的目录与探针定向 ASan、UBSan 各 3 项通过。累计表内公开通过 180 项 | 零新增启动。保留临时副本的应用异常和完整冷启动前置，未改原镜像、全局库或宿主权限 |
| 15:07–15:08 · M1-03 至 09 · 最终复核 | 保存私有六份并行观察脚本，逐一执行 Bash 语法检查。核对三张截图、主脚本摘要及 Git 排除状态。重跑锁定清单、lint、原生 sanitizers 和 Git 差异检查 | 181 项 Python 中 178 项通过，3 项缺私有输入跳过，原生 2 项通过。NAS 二次核查本任务容器、卷、BinderFS、试验运行目录为 0，私有 cgroup 与管道已回收，宿主 CPU 仍为 0 至 15 | 零新增启动。累计 27 轮应用分阶段实验，完整冷启动获准的一次仍未使用。待处理其他进程异常、统一启动配置与已知图层 |
| 15:21–15:25 · M1-06 · 交付复核 | Ubuntu Clang 18 报 VMAP 合成用例缺少 uint64_t 声明。测试片段补 stdint.h 后重跑。用封存源码复算 IKeystoreAuthorization.aidl 的 SHA-256 | 主机三项 VMAP 测试和 Linux CI 通过。GitGuardian 命中值与原始 AIDL 摘要一致，保留检查状态 | 零新增启动，未修改源码锁定或全局库 |
| 15:25–15:27 · M1-06 · 清理对照 | 主机模拟 Docker，向打包、Binder、Binder IPC 和启动脚本传入已有资源名。旧版三个用例的九个子场景失败，含提前退出、只借用镜像、构建失败和部分输出 | 登记退出处理前清空资源标识，仅在创建成功后记录。四份脚本语法检查、三项主机回归通过 | 临时目录已回收，无真实 Docker 或挂载操作。应用分阶段仍为 27 轮，未使用完整冷启动授权 |
