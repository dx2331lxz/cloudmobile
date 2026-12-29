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
| 16:05 · M1-03 · J46a 只读复盘 | 按原系统进程的 Start proc 逐 PID 匹配崩溃。网络栈 2、SE 1、电话 2、扩展服务 2、acore 2、搜索 3、LatinIME 1、设备锁控制器 1、外部存储 2、DocumentsUI 1。12 个应用 PID 各有两次 activity 拒绝。其余 5 个仅有 UID 1001、1068、1073 分别 4、2、4 次拒绝。Provision 3980 已取到服务，不在其中 | 同版 ActivityThread 第 9636–9638 行在 attachApplication 前获取 ActivityManager。网络管理就绪失败来自离线 netd 拒绝 firewallSetFirewallType。原系统进程约 743 ms 出现 2397 条 dropbox 未发布异常，另有 WebView、IStoraged 与桌面统计回调错误 | 零新增启动，原运行资源已回收。分别复核输入法与非应用 UID 的查询身份、错误上报时序及防火墙调用。拒绝不改为成功 |
| 16:06–16:07 · M1-03、10 · 主机与 NAS 对照 | 系统编译器缺标准头文件，切回项目 LLVM。独立用例在旧策略复现 LatinIME 身份未识别与 NAS 的 activity 缺 PID 审计。仅向已核实的用户 0 唯一预装输入法开放已发布的 activity，其他 UID 的访问决定不变 | 新用例、既有查询策略 ASan、UBSan 通过。清单、lint、sanitizers 预设通过，Python 183 项通过，3 项缺私有输入跳过，原生 2 项通过。NAS 新副本重编三个对象后导出 2 项和依赖 12 项一致 | 零新增启动。保留原镜像与 J46a 副本，主机临时目录回收。待验证运行时身份、绑定与后续依赖 |
| 16:08–16:12 · J47a · M1-03 至 10 | 归档传输首次因 tar 选项顺序未解包，修正后复核七份脚本摘要。原 SystemServer 2999、双 Zygote 2940、2821 早期间隔 10,107 ms。开机后与原 SystemUI 3718、Launcher3 3890 两次核对相隔 10 秒。两路实收 1702、3603 ms，阶段 1000、两个开机属性、实读解锁及两次桌面焦点通过 | LatinIME 5 个 PID 均取得 activity，各有两次 SurfaceFlingerAIDL 拒绝并因 DisplayEventReceiver 中止。UID 1001、1068、1073 共 5 个 PID 各两次 activity 拒绝。缺 InstallSystemProviders 时序、ART 实收 89 跳过和 25 执行，脚本在 APEX 通知缺失处失败。liblog 丢弃计数 499，dropbox 未发布异常 1187 条 | 第 28 轮，退出 1，任务峰值 498，内存 1 GiB，任务限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。按原版 DisplayEventReceiver 及 ComposerServiceAIDL 复验精确服务查询，保留记录不完整的失败 |
| 16:13–16:16 · M1-09、10 · 主机与 NAS 对照 | 同版 DisplayEventReceiver 第 38 行取得 ComposerServiceAIDL，第 71 行中止。独立输入法断言前测拒绝，新副本仅新增已发布的 SurfaceFlingerAIDL，保留旧接口和图形元数据拒绝。另为动画期间的空白副本构建临时双色图层工具 | 输入法 ASan、UBSan 通过，重链后动态导出和依赖不变。图层判定器前测缺模块，新增后 7 项合成用例通过，包含偏移、全帧范围、单比特和撤销反例。同版 javac 和 D8 编译成功。脚本生成首次遇嵌套终止符冲突，修正后七份脚本语法及摘要通过 | 零新增启动，保留历史原件。待测实际像素、图层移除和原动画存活。未改变设备或宿主访问范围 |
| 16:16–16:18 · J48a · M1-09 | 已核对原 SurfaceFlinger 1790、动画 1809、720×1280 截图 16,791 个非黑像素。图层工具启动前以 UID 1000 列出图层，8 秒超时返回 124。同一阶段原显示查询使用容器既有的 root 读取。r2 SurfaceFlinger 第 7200 行检查 DUMP，此时尚无 SystemServer | 退出 1，未到双 Zygote、输入法和像素测试。主机清单、lint、sanitizers 预设通过，Python 190 项通过、3 项缺私有输入跳过，原生 2 项通过 | 第 29 轮，任务限额、OOM 和 kill 事件 0。未采到最终峰值。容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。列表沿用同阶段已验证的只读查询身份，绘制及截图身份不变 |
| 16:16–16:20 · M1-03 · NAS 只读源码与增量编译对照 | 同版 SystemServiceRegistry 第 3026–3034 行为系统 UID 上报缺失服务。ActivityManagerService 第 10829、10863、11063 行异步记录事件和统计后又经同一注册器查询 DropBox。网络管理防火墙同步发生在链规则重放前 | 以既有闹钟任务的编译参数校验可复用范围。原版 ActivityManagerService 缺 PackageWatchdog、SdkSandboxManagerLocal 和 profiling.Flags，NetworkManagementService 的 5 个类均与合并包不同 | 仅构建对照，零新增启动，未替换不匹配的类。与 J48b 重叠，主机 I/O 有等待。保留原包和防火墙拒绝，核对如何仅阻断早期错误重复上报 |
| 16:19–16:22 · J48b · M1-09 | 原 SurfaceFlinger 1862、动画 1881 同轮在场，16,791 个非黑像素。复用原显示身份后列出 BootAnimation 及其子图层。工具在首帧握手前返回 EOF，未保留工具退出值和对应日志 | 退出 1，未启动 Zygote。r2 AndroidRuntime 第 1270–1284 行要求 ART、国际化与时区目录。单独执行工具时需显式传入实例里由 init 设置的环境与派生类路径，尚未确认 EOF 原因 | 第 30 轮，任务限额、OOM 和 kill 事件 0，峰值未采到。容器、卷、BinderFS、私有 cgroup、管道及运行目录已回收。按白名单传入同版环境并单独采集退出码和异常 |
| 16:21–16:25 · M1-03 · 主机与同版原件 | 校验原 ActivityManagerService 类摘要及反汇编。addErrorToDropBox 在字节码偏移 7、517、615 查询 DropBox、显示和锁屏服务。独立 JDK 17 测试先因缺诊断类失败，模拟原路径在缺服务时重复上报 | 仅为早期原系统进程的 WTF 预查 DropBox 是否已发布，缺失明确告警，已发布和其他路径调用原注册器。身份、事件、时序、服务异常与返回对象 4 项通过 | 本项零新增启动，临时测试目录已回收。尚未验证真实调用和服务重链。并行中的 J48c 未使用此改动 |
| 16:23–16:27 · J48c · M1-03 至 10 | 显式提供同版运行时目录及派生类路径。原 SurfaceFlinger 1777、动画 1796 的 PID 和启动时刻未变。临时背景上 (137,241) 起 64×32 像素先纯红后纯绿，矩形外不变。移除色块后全帧复原，再撤下背景，列表只剩原动画层，重新取得非黑画面。双 Zygote 3126、3027 及原 SystemServer 3178 早期间隔 9766 ms，开机后与 SystemUI 3877、Launcher3 4069 两次采样相隔 11 秒。闹钟 1701、3605 ms，阶段 1000、APEX 通知、解锁通过 | 4 个 LatinIME PID 均获取 activity 和 SurfaceFlingerAIDL，随后默认分配器声明及 SurfaceFlinger 查询被拒，均因缺 mapper 中止。锁屏上滑后观察脚本退出 1，未确认桌面焦点。ART 89 跳过、25 执行，缺一条。liblog 丢弃计数 337，dropbox 缺失异常 536 条 | 第 31 轮，严格 ART 退出 44。图层分项通过。峰值 501 个任务、1 GiB，任务限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道及运行目录已回收。复查输入法图形依赖及早期错误报告 |
| 16:25–16:33 · M1-03、10 · 主机与 NAS | JDK 25 按原类摘要和唯一 DropBox 调用替换。两端新类逐字节相同。其余方法反汇编相同，错误输入和已有目标均拒绝。合并包相对 J39a 只改一个类并增加一个类。独立输入法图形用例前测被拒，修复后通过 ASan、UBSan，保持 mapper 直接句柄拒绝 | 为减少 NAS 编译开销将 R8 堆限定 736 MiB，老年代持续 100%，210 次完整回收，约 166 秒用于垃圾回收。确认自建进程和输入路径后终止本次编译，无可用 DEX | 零新增启动，编译进程已退出，未动历史包。拟用同版 R8 在本地主机先比对已验证的 J39a，再生成受限副本。NAS 运行上限不变 |
| 16:33–16:34 · M1-03、10 · NAS 独立构建 | 同版 Gralloc5 分配器查询与 libbinder 加载 mapper 的路径已有 J37b、J38a 对照。新副本仅为预装 LatinIME 增加 SurfaceFlinger、已发布分配器查询及图形声明和 mapper 的 APEX 元数据。拒绝 accessor 与 mapper 直接句柄 | 重编服务管理器三个对象并核对 2 项导出和 12 项依赖。R8 输入初次读取遇缓存符号链接，未传送文件。仅接受相同隔离区内同版缓存的对应路径后重新核对 | 零新增启动。先在原 J39a 服务包独立验证输入法图形路径。服务错误报告改动另测 |
| 16:35–16:38 · J49a · M1-03 至 10 | 保留 J39a 服务包。已知图层四帧与 J48c 逐字节一致。原 SystemServer 3170、双 Zygote 3125、3026 早期间隔 10,094 ms。加 SystemUI 3886、Launcher3 4065 后两次采样间隔 10 秒。两路实收 1702、3604 ms，间隔 9351 ms 再查通过。阶段 1000、APEX 通知、用户解锁、上滑和两次桌面焦点通过。ART 90 跳过、25 执行，严格通过 | LatinIME 5381 只启动一次，4 个句柄和分配器、mapper 元数据均获准。退出采样仍为该 PID，输入法服务显示已绑定，客户为原 Launcher3，窗口可见值 0。未验证文字输入。其他进程有 14 个 PID 记录致命异常。liblog 丢弃计数 212，dropbox 未发布异常 1035 条，StartPackageManagerService 耗时事件未通过严格检查 | 第 32 轮，时序退出 45，六项并行观察均退出 0。峰值 489 个任务、1 GiB，任务限额、OOM 和 kill 事件 0。容器、卷、BinderFS、私有 cgroup、管道及运行目录已回收。核对早期错误上报及缺失时序 |
| 16:33–16:43 · M1-03、06 · 本地主机基线复核 | 校验 57 项输入，首次启动 R8 发现规则文件相对引用缺失。按原始构建规则再核对基本保留及 Kotlin 两个文件。复用同版 R8 和两核编译，先重建 J39a 参考 DEX | 实测 26,537,824 字节，SHA-256 `96244fc87f86dcbdf028a9b7ae551dfe25c9af0e987fb4a3f41072a2d07f8f92`，与 NAS J39a 安装包内原 DEX 一致 | 本项零新增启动。只在私有目录保存依赖和编译输出，待对照单点变更及同版归档对齐 |
| 16:43–16:47 · M1-03、06 · 主机和 NAS | 在同版 R8 输出的参考 DEX 与 J39a 相同后编译独立候选，实测 26,538,736 字节。传输后校验摘要，复用 r2 soong_zip、merge_zips 与 zipalign，分别重建参考包和候选包 | J39a 整包逐字节还原。候选包 63 个条目只变化 classes.dex，已核对对齐和其余条目。SHA-256 `5da4326f10eea7d5422d97c4ebe01a29c79bb79239d9a59b083474252a33bfc7` | 本项零新增启动。保留原包和原始类，独立副本验证缺服务告警、服务发布和原进程身份 |
| 16:48–16:51 · J50a · M1-03 至 10 | 原 SystemServer 3215 在角色等服务仍未发布时记录 4 条早期警告，dropbox 缺失异常由 J49a 的 1035 条降为 0，启动后原 PID 持有该服务。原双 Zygote 3163、3050 和系统进程早期间隔 10,342 ms。开机后与原 SystemUI 3935、Launcher3 4157 相隔 10 秒身份不变。两路实收 1702、3602 ms，阶段 1000、APEX 通知、用户解锁、图层和两次桌面焦点通过，输入法 5447 绑定到桌面 | 仍丢弃 237 条。缺包管理耗时、首次优化开始及拒绝码 6 记录，ART 89 跳过和 25 执行。因拒绝证据缺失退出 1，其他 14 个 PID 有致命异常。网络管理错误未采到，不能判断就绪。六项观察退出 0 | 第 33 轮，峰值 493 个任务、1 GiB，任务限额、OOM 和 kill 事件 0。独立读取一度超时，随后已复核容器、卷、BinderFS、私有 cgroup、管道和运行目录均回收。核对日志传输队列。主机清单、lint、sanitizers 通过，Python 194 项通过、3 项缺私有输入跳过，原生 2 项通过 |
| 16:54 · M1-03、06 · NAS 队列基线 | 同版 init.rc 要求 `net.unix.max_dgram_qlen=2400`，logdw 使用带凭据的数据报，liblog 的非阻塞写失败可产生丢弃计数。只读、断网、无能力的临时工具容器实测独立网络命名空间，队列为 10，宿主为 512 | 尚未测 Android 进程所在命名空间，不能据此认定丢失原因 | 零新增 Android 启动。工具容器已回收，宿主值不变。先核对仅对临时容器指定原版值的效果，再保留全部严格检查复验 |
| 16:55 · M1-03、06 · NAS 参数对照 | 同一工具镜像两次创建独立只读断网副本。仅第一次由 Docker 指定 Unix 数据报队列 2400，容器内分别读到 2400、10，均与宿主网络命名空间不同 | 两次运行均无有效能力。确认常规日志走非阻塞发送，写入失败累计丢弃，尚需联测 | 零新增 Android 启动。两个副本及卷无残留，宿主前后均为 512。下一轮限定测试副本按原版值启动 |
| 16:55–16:56 · M1-06 · J50b 启动前核验 | 首次从旧模板生成时摘要不一致，本地停止。改用 J50a 原脚本后核对完整差异，发现图层探针仍使用上一轮标识 | 启动前停止，原始图层与脚本未覆盖 | 零新增启动，无临时资源。保留该候选，下一版检查全部轮次引用 |
| 16:56–17:00 · J50c · M1-03 至 10 | 沿用 J50a 镜像、服务包、管理器和判据。实例独立网络命名空间启动和退出前读到队列 2400，宿主始终 512。原 SystemServer 3235 的退出事件样本 815 行，未见 liblog 丢弃计数。包管理 2001 ms、首次优化开始、ART 114 包 115 条（90 跳过、25 执行）及拒绝码 6 齐全。早期告警 4 次，DropBox 缺失异常 0，原进程持有服务 | 主脚本退出 0。双 Zygote 3190、3071、SystemUI 3954、Launcher3 4118 与系统进程开机后间隔 10 秒身份不变。双路实收 1702、3604 ms，9406 ms 后再查通过。图层、阶段 1000、解锁、APEX 和桌面焦点通过，输入法 5458 绑定原桌面。独立桌面观察在上滑后退出 1，缺两张复拍，另五项退出 0。15 个其他 PID 有致命异常，网络管理就绪再次记录防火墙类型设置被拒 | 第 34 轮。峰值 503 个任务、1 GiB，内存上限事件 1550，任务上限、OOM 和 kill 事件 0。临时容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。保留任务数前置检查并排查复拍退出点 |
| 16:59–17:00 · M1-06 · 本地主机 | 独立设计[四项启动参数检查](../../aosp/test_nas_profile.py)，首次导入缺少模块，新增[参数生成器](../../aosp/container17/diagnostic/nas_profile.py)后函数与命令行均通过。逐项核对资源、断网、队列、临时文件系统和异常 CPU 对 | 未运行 Docker。外层仍需检查可用 CPU、物理核、隔离、挂载与回收 | 零新增 Android 启动。待与 J50c 参数对照并在隔离实例实测 |
| 17:01 · M1-03、06、10 · J50c 复核及 NAS 参数对照 | 逐项比较 J50c 的 19 个基础参数，生成器输出 37 个参数元素，摘要跨主机一致。NAS 拒绝不相邻 CPU 对。J50c 上滑后相邻样本 491–494 个任务，随后降到 471，可能触发观察脚本低于 490 的前置条件，退出点未直接记录 | 按首次启动和致命异常 PID 关联到 8 类进程，含 5 个系统范围 PID。应用查询记录 20 条 activity 拒绝，系统范围另有 5 个 PID 各两条 | 零新增启动。保留阈值，增加有界等待和退出位置，复测输入和资源配置 |
| 17:02–17:05 · J51a · M1-03 至 10 | 首次实用生成器的 19 项配置。原系统进程 3213、双 Zygote 3168、3075 早期间隔 9451 ms。双色图层、ART 90 跳过及 25 执行、阶段 1000、APEX、拒绝码 6、用户解锁和两路实收 1702、3603 ms 通过，9438 ms 后复核。桌面观察遇到 499 个任务，按原阈值等待后成功上滑，原 SystemUI 3878、Launcher3 4061 的焦点和两张复拍已取得。LatinIME 4473 绑定原桌面 | 在权限控制器绑定、输入法和桌面同时存活时达到 512 个任务，限额事件 1。主脚本在零事件检查退出 1，未执行输入。五进程观察退出 7，目录观察退出 2，其他四项退出 0。末次样本共 814 行，liblog 丢弃计数 45。其他 15 个 PID 有致命异常，网络管理就绪失败 | 第 35 轮，内存峰值 1 GiB，上限事件 162，OOM 和 kill 事件 0。宿主队列 512，临时容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。主机清单、lint、sanitizers 通过，198 项 Python 和 2 项 C++ 通过，3 项私有输入跳过。核对任务峰值和其他采样时机 |
| 17:07–17:11 · J51b · M1-03 至 10 | 在观测前有界等待任务数回落，六项观察均退出 0。双 Zygote 3137、3052、SystemServer 3175、SystemUI 3845、Launcher3 4061 开机后间隔 10 秒身份不变。两路 1702、3604 ms，9455 ms 后复核。ART 90 跳过、25 执行，图层、阶段 1000、APEX、用户解锁和两次桌面焦点通过，输入前峰值 496 个任务。控制台进程内接口经隔离命令传输上滑进入应用列表，点击搜索框后 LatinIME 5343 显示键盘，原桌面仍为客户，窗口值 3 | 文字输入前的窗口检查返回 DEAD_OBJECT，本次未输入。开机后约 126 秒出现线程创建失败，原系统进程退出，动画再次运行，开机属性仍为 1。任务上限事件 2，主脚本退出 1。网络管理就绪仍失败。未开启 ADB 或监听端口 | 第 36 轮。峰值 512 个任务、1 GiB，内存上限事件 363，内核 OOM 和 kill 事件 0。宿主队列 512，临时容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。排查长时峰值，复测文字输入和原进程存活 |
| 17:16 · M1-07 · 本地主机 | 将 J51b 实测的开机完成 1、动画 running、退出标志 0 组合放入同版合成容器属性。当前 verify_container_properties 接受了矛盾状态 | 只复现属性检查漏报。完整脚本另有显示等检查，未据此认定完整脚本误通过 | 零新增启动，无资源变更。为容器单独增加动画状态和缺失、重复反例 |
| 17:14–17:22 · J52a · M1-03 至 10 | 在空白卷的双 Zygote 启动前设置 r2 的广播并发队列数为 2，前后台均实读 2。原 SystemServer 3217、双 Zygote 3171、3087 早期间隔 9564 ms，连同原 SystemUI 3894、Launcher3 4118 在 17:16:58 和 17:17:10 的身份相同。双路实收 1702、3605 ms，ART 90 跳过、25 执行、拒绝码 6、双色图层、阶段 1000、APEX、解锁及桌面复拍通过。原 LatinIME 4492 绑定桌面。六项观察退出 0，分阶段开机检查通过 | 屏幕自动休眠后焦点回到通知栏，重新唤醒并上滑可回桌面。输入验证中断，未输文字，等待结束标记超时退出 68。退出时系统进程仍为 3217，开机 1、动画 stopped、退出标志 1，跨过 J51b 的故障时间。早期告警 4 条，DropBox 缺失异常 0，末次事件样本 1118 行，丢弃计数 387。其他 40 个 PID 记录致命异常，防火墙类型设置仍被拒绝 | 第 37 轮。峰值 510 个任务、1 GiB，内存上限事件 1129，任务上限、OOM 和 kill 事件 0。队列宿主 512、副本 2400。容器、卷、BinderFS、私有 cgroup、管道和运行目录已回收。仅单次观察，待验证集成镜像、自动进入桌面和长时峰值 |
| 19:25–19:27 · M1-06、07 · 主机复核 | 容器属性测试 14 项，修改前 30 个失败子场景，增加动画停止及退出标志检查，拒绝重复必需属性后全部通过。Cuttlefish 不要求动画状态。另查 J52a 日志 189–191 行，ART 触发前两次 stat 均报目录不存在，空字符串比较误过。J11 的目录创建和挂载实际在 ART 触发后 | 撤回早期检查能证明用户目录已就绪的推论。后续镜像挂载验证、解锁、桌面实测有独立证据。集成版在 ART 完成后检查目录存在性及身份 | 零新增启动。集成镜像允许在原范围内重复完整冷启动，另列次数。保持断网、2 核、1 GiB、512 个任务、独立空白数据 |

## NAS 离线集成镜像

2026-12-16，北京时间。沿用分阶段副本的资源和隔离范围。完整启动累计包含历史十次，应用分阶段停在 37 轮。以启动 Android init 为一次，单独注明构建和启动前失败。

| 时间与任务 | 方法 | 结果与开机位置 | 次数、恢复与下一步 |
|---|---|---|---|
| 19:28–19:30 · M1-06、12 | 核验 J52a 脚本、镜像及组件输入，在独立暂存卷复用安装步骤。导出未启动基础镜像和静态文件。按 r2 原编译参数重编未插入测试闹钟的 Handler。独立桌面健康测试在脚本缺失时 6 组失败，新增检查后 6 组通过 | 暂存包 1604 项。保留原始签名和网络限制。如实检查用户 0 解锁及 QuickstepLauncher 当前焦点，通知栏或仅有前台应用记录被拒 | 零新增启动。暂存容器和卷已回收。下一步移除探针并合成镜像 |
| 19:30–19:33 · M1-06、12 | 从 J52a 的 R8 输入去掉 NasAlarmProbe 两个类，用无探针的 AlarmHandler 和原版 LockSettingsService 替换两处调用。反汇编核对触发、投递和重新调度。保留早期 DropBox 修复和无驱动状态读取保护 | 同版 R8 输出 DEX 26,536,692 字节，跨机摘要一致。与 J52a 的 63 个条目比较仅 classes.dex 变化。对齐通过。新包 SHA-256 `876f19fd098d771eab244ba840aef4bffbbefe6739baa21cb8b71e95c775aac8` | 零新增启动。保留旧包、编译输出及对照输入。导入后核对完整导出 |
| 19:33–19:36 · M1-06、12 | 按清单合并静态输入，整体替换 init 目录，保留原版全局库，私有 libbinder 仅安装在 cm17 目录。导入运行层后只为未启动副本加上 init 服务、启动入口和健康检查 | 运行层摘要 `3c7495cd6a6df746e07a0b676189be1d88d07ebe83b44a236446cedc650308c9`。未启动 init 的工具容器读取 5 个脚本和 rc，均为 0:0、0644。原生 sh 语法检查通过。早期工具未有生成的 linkerconfig，原生链接器报告警告 | 零新增启动，工具容器已回收。完整系统导出比对另记，开始独立集成验证 |
| 19:36:53 · I1a · M1-06 | 启动前由宿主普通用户检查 mmap 随机化参数 | 读取权限不足，在创建运行目录前停止 | 零新增启动，无资源变动。改回由只读、断网、无能力的工具副本检查，保留 32/16 判据 |
| 19:37:12–19:37:16 · M1-12 | 运行层导入后，对未启动副本执行 Docker 导出，与合成 tar 逐项比对，另测镜像内 sh、stat 和 sleep | 校验 6082 个路径通过，包含文件内容、属主、模式、链接及能力。工具模式使用回退链接配置，目录模式正确 | 零新增启动。导出容器和工具容器已回收。I1b 正在单独验证 |
| 19:37–19:38 · I1b · M1-06、07、12 | 首版镜像由 init 启动 cm17-desktop，私有挂载及资源核对通过 | keystore2 首个 PID 23 收到 SIGABRT，重复退出后 init 停机。退出前未取到 logcat。对照 offline.rs 发现镜像虽为只读根，但缺三处逐文件只读挂载，违反启动前置 | 集成第 1 次，完整累计 11 次。容器、卷、BinderFS 和私有 cgroup 已回收。增加镜像内只读绑定，不改变校验逻辑 |
| 19:38–19:40 · I2a · M1-06、07、12 | 为三处校验对象添加来自只读根的逐文件绑定。init 自动完成 Gatekeeper、密钥、ART、图形、网络和双 Zygote 启动，原系统进程 540、双 Zygote 485 和 419、SystemUI 1068、Launcher3 1256。用户 0 解锁、开机 1、动画停止、退出标志 1 | 窗口命令请求收起锁屏后焦点仍为 NotificationShade，Launcher3 只是 mFocusedApp。实读系统超时 1800000 ms，窗口覆盖 10000 ms，屏幕因超时休眠。等待前台焦点超时退出 1，健康检查没有误过 | 集成第 2 次，完整累计 12 次。峰值 491 个任务、1 GiB，内存限额事件 40，任务限额、OOM 和 kill 均为 0。副本及卷已回收。改用空白用户条件下的一次正常上滑 |
| 19:41–19:45 · I3a · M1-06、07、12 | 镜像 `db2fd7daf8f2` 在确认用户 0 已解锁、设备未锁定、亮屏、Launcher3 是前台应用且通知栏占据窗口时上滑一次。启动后 48 秒取得 QuickstepLauncher 窗口，199 和 200 秒复核仍为该窗口。截图 720×1280 含图标和搜索框。双 Zygote 525、467、SystemServer 562、SystemUI 1007 与 Launcher3 1252 的 PID 及启动时刻未变，阶段 1000 返回 | 首次集成自动桌面退出 0，Docker 健康，动画自然停止，实际属性对照原产品指纹通过。退出日志其余 25 个 PID 记录致命异常，离线防火墙类型拒绝、odsign 验证 0 仍在。原系统进程持续越过旧版崩溃时刻 | 集成第 3 次，完整累计 13 次。峰值 501 个任务、950816768 字节。任务和内存上限事件、OOM 与 kill 均为 0。容器、临时卷、BinderFS、管道和私有 cgroup 已回收。私有截图和镜像归档已保留 |
| 19:44–19:45 · M1-12 · 主机 | 对首版后台健康检查独立构造 ADB 状态读取失败、服务显示停止但存在进程两个反例，均误通过。实测 I3a 服务属性为空，pidof 返回 1 | 对属性查询失败和进程存在分别拒绝，状态只允许空值或 stopped。修复后 6 组主机存活测试通过 | 零新增启动。更新镜像内健康脚本后以新 ID 重测。检查模式增加实际属性和原产品指纹对照 |
| 19:46–19:49 · M1-12 · I4 归档与主机回归 | 归档独立镜像和启动器。验证压缩流、校验表、无仓库标签、两层文件系统、amd64、配置摘要及 /init second_stage。使用同一 NAS 的 Docker 重新加载归档，保留已有缓存 | 镜像 ID `305458d6c1db5cb3df7a95bb88801a12576c7b8348cb898244d0d0485629a96d`。归档 1426597505 字节，SHA-256 `3b37a1238aac4fb77629361037127e8b3d3b7b5d7e43340f93c2dff31d8f1f55`。主机清单、lint、sanitizers 通过，214 项 Python、2 项 C++ 通过，3 项私有输入跳过 | 归档验证零新增启动。未做跨机测试。I4a 运行另记，下一步使用包内启动入口复验 |
| 19:45–19:49 · I4a · M1-06、07、12 | 新健康检查核对 adbd 进程和属性，镜像 ID 前缀 305458d6c1db。双 Zygote 480、429，SystemServer 508、SystemUI 966、Launcher3 1197 全程采样身份一致。第 40 秒取得桌面前台，190 和 191 秒复核通过，阶段 1000 返回。末次截屏可辨识，原产品指纹及动画检查通过 | 退出 0，Docker 健康，未见任务限额。保留网络管理防火墙类型拒绝和签名验证 0。其他 25 个 PID 有致命异常 | 集成第 4 次，完整累计 14 次。峰值 500 个任务、809177088 字节。内存限额、任务限额、OOM、kill 均为 0。容器、卷、BinderFS、管道及 cgroup 已回收。下一轮由离线包启动 |
| 19:49–19:53 · I4b · M1-06、07、12 | 同一镜像归档重新加载后，直接执行私有包 start.sh --check，使用另一份独立空白数据。原双 Zygote 457、409，SystemServer 486、SystemUI 921、Launcher3 1175。第 40 秒获得 QuickstepLauncher 前台，191 秒仍在前台，五个进程的 PID 和启动时刻一致。阶段 1000 返回 | Docker 健康、两次 720×1280 桌面截屏、原产品指纹和三项开机动画状态通过。其他 25 个 PID 仍有致命异常，防火墙类型拒绝和签名验证 0 仍在。未测控制台文字输入 | 集成第 5 次，完整累计 15 次。退出 0，峰值 494 个任务、878493696 字节。内存限额、任务限额、OOM、kill 均为 0。容器、卷、BinderFS、管道及 cgroup 已回收。保持清理状态，另验普通前台入口 |
| 19:53–19:55 · I4c · M1-06、07、12 | 用普通终端连接执行离线包 start.sh，无检查参数，独立空白数据。双 Zygote 470、427，SystemServer 504、SystemUI 934、Launcher3 1171。42 秒取得真实桌面窗口。Docker 健康，保持同一窗口后由前台终端发送 Ctrl+C | 正常退出 0，峰值 488 个任务、877858816 字节。任务和内存限额、OOM 及 kill 事件均为 0。另两轮有 150 秒观察，本轮仅验证启动与交互式停止 | 集成第 6 次，完整累计 16 次。确认两容器及卷、BinderFS、私有 cgroup、临时管道及运行目录回收。保留私有离线镜像、启动器和校验表。下一步跟踪系统服务和控制台限制 |
| 19:58 · M1-06、07、12 · 主机 | 复核 I4 判据，增加屏幕、锁定、焦点应用与查询失败的反例。核对实际 Docker 参数 | 原桌面检查 9 组测试有 24 个子项失败。I1 至 I4 峰值与配额记录仅覆盖 Android 主容器，工具容器另有额度，原数据不足以证明两者合计满足上限。没有证据表明已经合计超限 | 零新增启动。改为在两个容器之间分配总预算，重新核对首次进程身份、实际亮屏与回收条件 |
| 19:59–20:01 · M1-07、12 · 主机 | I5 桌面检查同时比对 mWakefulness、screenState、用户 0 的设备锁和两种焦点。进程首次出现便记录并二次核对 PID 和启动时刻，遇到属性查询失败即拒绝。另用 I4b 日志对照五个进程的原始启动记录 | 桌面 9 组、启动函数 4 组通过。I4b 的 init、Zygote 和 ActivityManager 唯一启动与已记录身份吻合。将入口加入同一运行层，生成新镜像 ecaab22b78ee | 主机对照和构建零新增启动，未启动的组装副本已回收，I5a 单列 |
| 20:01–20:03 · I5a · M1-06、07、12 | 两个容器分别限制 508 和 4 个任务、1008 与 16 MiB、1.95 与 0.05 核，使用同一 CPU 对。Android 实际已亮屏、解锁并取得两处 QuickstepLauncher 焦点。电源服务同时输出全局 mWakefulness=Awake 和显示组 mWakefulness=1，原唯一行判据错误拒绝，前台阶段超时退出 1 | 主容器峰值 493 个任务、827482112 字节，任务限额事件 0。辅助容器峰值 8 个任务、8286208 字节，调用 docker exec 期间累计 65 次任务限额事件。两者内存限额、OOM、kill 均为 0。本轮未通过 | 集成第 7 次，完整累计 17 次。容器、卷、BinderFS、管道及两个私有 cgroup 已回收。移除工具容器的 exec 查询，用一次启动报告核验设备。兼容已观测到的显示组行，单独数字、矛盾状态仍拒绝，9 组主机回归通过 |
| 20:04–20:05 · M1-06、07、12 · 主机 | 构造缺失、重复、父进程或启动 PID 错误的记录，空黑、截断和仅状态栏有内容的帧，模拟 Docker 查验失败、删除失败、删除后仍可见及非零退出 | 启动记录和截屏 3 组通过。监督脚本原来对无效退出码在 macOS 上返回 255，改为明确退出 1 后 2 组通过。删除结果不确定时停止拆除后续依赖，保留临时卷和管道。正常退出按 Android、工具副本、卷顺序回收并传递真实退出码 | 零新增启动。I6a 正在独立观察。工具副本启动时曾短暂记录 5 个任务，后续将其预算调到 8，主容器相应改为 504，合计仍为 512 |
| 20:05–20:06 · M1-06、07、12 · 主机 | 按 Android 504、工具副本 8 个任务调整预算，增加峰值与配额比对，成功提示移至回收通过之后。执行锁定清单、lint、Debug 和 sanitizers | 公开 Python 227 项和 C++ 2 项通过，3 项缺少私有输入跳过。sanitizers 同 2 项通过 | 零新增启动。下一步在配套离线包验证最终运行器 |
| 20:03–20:07 · I6a · M1-06、07、12 | 镜像 f27557245221 在 508 和 4 个任务的配置下运行。工具容器只在启动时报告一次设备信息，无额外 exec。双 Zygote 486、436，SystemServer 520、SystemUI 955、Launcher3 1148 与原始启动来源逐个对应。第 41 秒取得前台，192 和 193 秒复核五进程、亮屏、解锁、两处焦点和非黑桌面通过 | 原产品指纹、动画退出、阶段 1000、Docker 健康和回收通过。离线防火墙类型拒绝、签名验证 0 以及 25 个其他 PID 的致命异常仍在。Android 峰值 496 个任务、803782656 字节，工具副本峰值 5 个任务、5439488 字节。两组任务和内存上限事件、OOM 和 kill 均为 0，工具副本峰值仍比自身配置多 1 | 集成第 8 次，完整累计 18 次。退出 0，容器、卷、BinderFS、管道和两个 cgroup 清零。后续启动器预留 8 个工具任务，主实例限 504，并单独检查两边的峰值 |
| 20:06–20:07 · M1-12 · I6 归档 | 对照宿主启动器与镜像内五项入口输入，镜像 ID `f27557245221f534a5c9cbfa43bcfc67e24ed9ebe8efa1f8b8ad662c1a716442`。新目录导出离线包、检查压缩流与两份校验表，在本机有缓存条件下重新加载 | 归档 1426630576 字节，SHA-256 `c1ce48421448992a713d23edea3acd1d45c4a88880313394ede16d4000e079ef`。加载 ID 一致，linux/amd64、两层、无标签，入口 /init second_stage。完成后外层显示日志的相对路径多退一级，单独从原目录读取并复核通过 | 零新增启动。保留 I4 作为对照。下一轮只使用 I6 包内入口和空白数据 |
| 20:09 · M1-12 · 私有输入复核 | 用已提交代码对照 NAS 的入口、组装脚本、包内启动器、属性、资源、图像检查及验证工具 | 14 份文件 SHA-256 逐一对应。对照的是镜像组装输入和包内脚本，运行层 6082 路径的核对另见前文 | 零新增启动，不变更运行副本。I6b 另记 |
| 20:07–20:12 · I6b · M1-06、07、12 | 同一 NAS 重新加载 I6 后只运行归档入口 start.sh --check。双 Zygote 648、481，SystemServer 710、SystemUI 1341、Launcher3 1528 与启动日志及首次 PID 和启动时刻一致。第 92 秒取得 QuickstepLauncher 前台，251 和 257 秒复查仍亮屏、已解锁，两次 720×1280 无损截屏均有真实桌面，阶段 1000、原产品指纹、动画和 Docker 健康通过 | 两组 cgroup 同一 CPU 对，1.95 和 0.05 核、1008 和 16 MiB、504 和 8 个任务。实际峰值分别为 495 和 6 个任务、1056964608 和 7737344 字节。主实例内存限额事件 4195 次，辅助为 0。均无任务限额、OOM、kill。其他 27 个 PID 记录致命异常。防火墙类型拒绝和签名验证 0 仍在 | 集成第 9 次，完整累计 19 次。退出 0。两个容器与 cgroup、临时卷、BinderFS、管道全回收。私有证据移出离线包，重新验证启动器校验表。下一轮验证普通前台和 Ctrl+C |
| 20:13–20:15 · I6c · M1-06、07、12 | 从 macOS 普通终端入口运行 I6 离线包 start.sh，独立空白数据。原双 Zygote 582、490，SystemServer 630、SystemUI 1223、Launcher3 1472。第 78 秒真实 QuickstepLauncher 取得窗口焦点。Docker 健康后由前台发送 Ctrl+C，正常退出 0 | Android 峰值 496 个任务、1056964608 字节，辅助容器峰值 6 个任务、7749632 字节。主实例内存限额事件 2768 次，辅助为 0。两组任务限额、OOM、kill 事件均为 0。本轮验证前台运行和停止，150 秒复拍见 I6a 和 I6b | 集成第 10 次，完整累计 20 次。两容器及 cgroup、临时卷、BinderFS、管道和工作目录均已回收，离线包校验表复核通过。无在运行的测试实例。保留实验镜像及私有归档 |
| 20:18–20:19 · M1-06、12 · 主机 | I6 复审后模拟最后一次健康读取后 cgroup 消失、退出 137 且回收出错、中央区仅少量极暗像素 | 原版均复现误判。清理前新增实际进程、cgroup 与健康证据检查，资源缺失仍有序回收并失败。保留原非零退出值。截屏拒绝稀疏暗点。监督脚本 4 组、启动和像素 3 组通过 | 零新增启动。I6b 有完整资源记录，I6c 普通退出有效。保留 I6 历史，复验改进版 |
| 20:20–20:21 · M1-07、12 · 主机和组装 | 上滑请求复用桌面检查的用户、单进程、唯一应用和窗口、亮屏与设备状态。增加两个预备状态模式及冲突记录反例。读取属性和目录逐项核验命令退出状态，组装前登记本次副本的清理逻辑 | 14 组桌面主机测试和脚本语法通过。生成 I7 镜像 39f8db82d8b8。组装副本未启动并已回收 | 零新增冷启动。使用原运行层、504 和 8 个任务的配额复验 |
| 20:22–20:24 · M1-06、12 · 主机 | 补测组装中断、目录和属性查询失败。组装模拟最初从被重定向的标准输出找删除结果，改为检查临时目录内的删除标记。监督脚本 6 组通过。全量回归发现 1 项旧安装器测试仍匹配单条 Zygote 语句和首个 awk 程序 | 改为要求两个 Zygote 和开机属性都逐项核对，区分 /mnt 和 /data 两个程序，分别执行正反例。定向回归通过。其余 235 项 Python 通过，3 项跳过。C++ 两套配置通过 | 零新增启动，完整回归重跑中。I7a 单列 |
| 20:24 · M1-06、07、12 · 主机 | 挂载检查更新后再次执行锁定清单、lint、Debug 与 sanitizers | 239 项 Python 中 236 项通过，3 项缺少私有原库和 EGL 输入跳过。两套配置分别通过相同 2 项 C++，合计 238 项公开检查通过 | 零新增启动。I7a 运行和归档另记 |
| 20:24–20:26 · M1-12 · I7 归档 | 私有包导出、压缩流校验、两份校验表和同一 NAS 缓存下重载。核验 amd64、两层、无仓库标签及 /init second_stage。组装输入与包内工具共 14 份逐项对照 | 镜像 `39f8db82d8b8c344d6c4d41ecae9fc001f4fd70efe882272f4861495fab172ad`。归档 1426630130 字节，SHA-256 `e607eaeb9362204789678b445aab6696500ccce6f16b5d909e85a4f5c86a4138`。重载 ID 一致 | 零新增启动，保留 I6。I7a 正在观察，下一步使用 I7 包内入口 |
| 20:21–20:27 · I7a · M1-06、07、12 | 新入口统一校验唤醒前、上滑前和桌面条件，最终回收前再读取容器状态与 cgroup。前置准备约 65 秒，启动 Android 后第 110 秒取得 Launcher3 焦点。双 Zygote 862、634，SystemServer 936、SystemUI 1491、Launcher3 1683 与启动来源一致。第 262 和 265 秒复核亮屏、解锁、窗口与进程身份通过 | 两次非黑截屏、原始属性、阶段 1000 和 Docker 健康通过。主实例峰值 504 个任务、1056964608 字节，内存上限事件 8500 次。工具副本峰值 6 个任务、12140544 字节，无内存限额事件。两组无任务限额、OOM 或 kill。仍有离线防火墙类型拒绝、签名验证 0、其他 25 个 PID 致命异常 | 集成第 11 次，完整累计 21 次。主动删除前的最终状态核对及回收通过，退出 0。两容器和 cgroup、临时卷、BinderFS、管道均已回收。主实例峰值等于配额，应用负载余量尚未验证 |
| 20:27–20:31 · I7b · M1-06、07、12 | 重新加载后使用 I7 私有包 start.sh --check。前置约 19 秒，Android 启动后 46 秒自动取得桌面焦点，197 和 198 秒再次核验。双 Zygote 481、427，SystemServer 517、SystemUI 970、Launcher3 1155 始终一致。真实亮屏、解锁、两处焦点、两次非黑截屏、原始属性和阶段 1000 通过 | Android 峰值 492 个任务、914841600 字节，辅助副本峰值 6 个任务、7491584 字节。两者任务和内存限额、OOM 和 kill 均为 0。其他 25 个 PID 记录致命异常，防火墙类型拒绝与签名验证 0 保留 | 集成第 12 次，完整累计 22 次。最终存活核验和回收通过，退出 0。两容器、卷、私有 cgroup、BinderFS 和管道均已清除。运行记录移出交付目录。独立审查发现宿主身份查询失败的误判风险，补强运行器后复验 |
| 20:30–20:32 · M1-06、12 · 主机与归档 | 对宿主身份查询两侧均失败、读取命名空间或 cgroup 失败仍能通过的独立审查反例，逐项要求返回成功、非空和有效格式，再比较。增加同命名空间、不同 inode 和畸形值用例 | 监督脚本 7 组通过。新目录复用 I7 归档，仅更新 run.sh 并重新生成启动器校验表，表自身 SHA-256 `911f5819f0a3a02dc07a0718619e66f0f52f34d164752052968562b3328958f9`。归档摘要不变，14 份文件核验通过 | 零新增启动。此前实测具备独立 cgroup 和命名空间，反例涉及查询失败的处理，仍需使用新启动器复验 |
| 20:33–20:34 · M1-06、12 · 主机 | 对宿主启动器复跑锁定清单、lint、Debug 及 sanitizers，覆盖宿主与容器的查询失败、命名空间冲突、空值、错误格式和 inode 不匹配 | 240 项 Python 中通过 237 项，3 项缺少私有输入跳过。同 2 项 C++ 均通过，公开合计 239 项 | 零新增启动。I7c 的宿主挂载和资源检查通过，等待 Android 自动进入桌面 |
| 20:32–20:36 · I7c · M1-06、07、12 | 同一 I7 镜像和加强查询后的归档入口。准备约 62 秒，宿主及容器的命名空间和私有 cgroup 核验通过。双 Zygote 738、521，SystemServer 793、SystemUI 1456、Launcher3 1675，首次上滑后仍是 NotificationShade。电源日志明确显示窗口活动超时 10000 ms 覆盖用户值 1800000 ms。复核时 mWakefulness=Asleep、屏幕关闭，前台应用仍是 Launcher3 | 前台等待超时，退出 1，未误报通过。主实例峰值 488 个任务、1056964608 字节，内存限额 7144 次。工具副本峰值 6 个任务、7749632 字节，无内存事件。两者无任务限额、OOM、kill | 集成第 13 次，完整累计 23 次。两容器及 cgroup、临时卷、BinderFS 和管道回收。仅在启动阶段保留未锁定空白用户、亮屏及通知栏焦点检查，补充有限重试，禁止对已经进入桌面或处于其他前台的场景自动输入 |
| 20:38 · M1-07、12 · I8 组装 | 只修改启动时的通知栏处理。每次上滑都重新核验用户、亮屏、前台应用、窗口、原系统及桌面进程。按序号等待回执，给界面两秒响应。最多三次，已取得桌面、屏幕关闭或失去条件时不再发送 | 基于原运行层生成独立镜像 5c0484fde2f9。脚本语法检查通过。宿主查询加严版已通过上轮独立增量审查 | 零新增冷启动。未启动的组装副本已回收，待空白数据复验 |
| 20:43 · M1-07、08 · 主机 | 在临时目录模拟 I7c 上滑未生效、回执失联、顺序错乱、熄屏、锁定、前台变更和输入命令失败。使用 I8 的实际桌面判断和两端脚本，覆盖直接到桌面及第 1、2、3 次上滑后到桌面 | 9 组主机测试通过。未满足条件不再请求，三次后拒绝第四次，上一回执缺失或未执行成功时不推进 | 零新增启动。I8a 实机首次上滑到桌面，后续重试分支当前仅有主机模拟 |
| 20:42–20:45 · M1-12 · I8 归档与主机 | 校验压缩流、启动器、归档与 14 份输入，使用同一 NAS 本地缓存重载。linux/amd64、无仓库标签、两层、入口 /init second_stage | 镜像 `5c0484fde2f9a3a2d7cf90bcff26d29e096c37870c796b3e50062089e8b04370`，归档 1426630866 字节，SHA-256 `872eb1e9b76b27f26d204ecdf3c280cd68f16b8de95d85e78c894abe64f813bd`。锁定清单、lint、Debug 与 sanitizers 通过。249 项 Python 中通过 246 项，跳过 3 项缺私有输入的用例，同 2 项 C++ 通过 | 零新增启动。公开合计 248 项通过。I8a 和包内入口实测另记 |
| 20:38–20:44 · I8a · M1-06、07、12 | 启动器准备约 74 秒，启动 Android 后第 111 秒首次上滑即到达桌面，第 270 和 271 秒复核。双 Zygote 716、529，SystemServer 774、SystemUI 1465 和 Launcher3 1711 与启动来源、首次 PID 和启动时刻一致，阶段 1000、开机属性、亮屏、解锁、两处焦点与两次非黑截屏通过 | 主实例峰值 500 个任务、1056964608 字节，内存限额事件 7059 次。辅助容器峰值 6 个任务、12292096 字节，无内存限额。均无任务限额、OOM 或 kill。其他 26 个 PID 有致命异常，防火墙类型拒绝与签名验证 0 仍在 | 集成第 14 次，完整累计 24 次。Docker 健康、最终存活和回收检查通过，退出 0。两容器和 cgroup、卷、BinderFS、管道均已释放。下一步执行包内入口 |
| 20:45–20:49 · I8b · M1-06、07、12 | I8 归档重载后执行包内 start.sh --check，另一份空白数据。前置约 16 秒，Android 启动 43 秒到达桌面，一次上滑。第 194 和 195 秒复核双 Zygote 476、427，SystemServer 511、SystemUI 955、Launcher3 1173 与原始身份一致，两次非黑截屏、阶段 1000、动画、实际属性、亮屏解锁和双焦点通过 | 主实例峰值 500 个任务、824750080 字节。辅助容器峰值 6 个任务、8310784 字节。无任务和内存限额、OOM 或 kill 事件。离线防火墙类型拒绝、签名验证 0 与其他 25 个 PID 致命异常仍在 | 集成第 15 次，完整累计 25 次。Docker 健康、最终存活及回收通过，退出 0。两个容器及 cgroup、卷、管道、BinderFS 已回收，私有证据已移出包目录，启动器校验表通过。下一步复验普通入口 |
| 20:49–20:51 · I8c · M1-06、07、12 | 本地前台入口连接 NAS，运行 I8 私有包 start.sh，无额外检查参数。前置约 15 秒，Android 启动后 42 秒取得桌面窗口。原双 Zygote 467、412，SystemServer 496、SystemUI 930、Launcher3 1167。首次上滑成功，Docker 健康后通过终端 Ctrl+C 停止 | 普通模式退出 0。主实例峰值 497 个任务、848035840 字节，辅助容器峰值 6 个任务、7761920 字节。任务及内存限额、OOM、kill 均为 0。I8 三轮均首次上滑成功，重试仅有主机模拟。独立测试者对照旧版 24 个场景中 21 个失败，I8 全部通过 | 集成第 16 次，完整累计 26 次。容器、卷、BinderFS、两个 cgroup、管道及工作目录均已回收，启动器校验表复核通过。未保留测试实例。保留离线镜像及归档，系统服务、实时控制台等限制见阻塞记录 |
| 20:54–20:57 · M1-07、08、12 · I8 纠错与 I9 组装 | 独立复审模拟在 I8 第 2 次请求发出后 50 ms 已回到桌面，100 ms 时仍执行上滑。上文 20:38 的停止条件仅反映发出请求时的检查，20:43 的模拟未覆盖请求在途时的变化。I8 三次实机记录均为一次上滑 | I9 在执行方取到请求后再次由系统用户采样，最后读取窗口。请求到确认超过 2 秒、确认早于检查或确认后等待超过 250 ms 时不执行。初始唤醒和三次上限不变。状态检查和输入并非原子操作 | 零新增冷启动。未启动的组装副本已回收。保留 I8，验证新镜像 c0bf9c173615 |
| 20:57–21:02 · I9a · M1-06、07、12 | I9 执行方请求系统用户重新采样，首次上滑到桌面。准备约 31 秒，Android 启动后第 61 秒取得真实 Launcher3，213 和 216 秒复核。双 Zygote 596、528，SystemServer 626、SystemUI 1091 和 Launcher3 1271 与启动记录和首次身份一致。两次非黑截屏、亮屏、解锁、双焦点、原始开机属性和阶段 1000 通过 | 主实例峰值 500 个任务、1056964608 字节，内存限额事件 852 次。辅助容器峰值 6 个任务、12697600 字节，无内存事件。两组任务限额、OOM 和 kill 事件均为 0。其他 25 个 PID 记录致命异常，防火墙类型拒绝、签名验证 0 未解决 | 集成第 17 次，完整累计 27 次。最终存活、Docker 健康和回收通过。退出 0，两个容器及 cgroup、卷、BinderFS、管道已回收。下一轮验证归档入口 |
| 21:00–21:02 · M1-07、12 · I9 归档与主机 | 执行归档及压缩流、校验表核验。同一台有缓存的 NAS 重载，linux/amd64、两层、无标签、入口 /init second_stage。锁定清单、lint、Debug 和 sanitizers 通过 | 镜像 `c0bf9c173615263c249ed9e533c79bd58620631cb10554519324a7524972a53b`。归档 1426597966 字节，SHA-256 `7975f11b52a9dafcc2ea027a0e1de28206ea981841b97ca5e7e228bd36338dac`。255 项 Python 中 252 项通过，3 项私有输入跳过，另有 2 项 C++ 通过 | 零新增启动。公开合计 254 项。保留 I8 作为对照 |
| 21:08 · M1-07、08、12 · 主机复核 | 两端实际脚本用本地管道和模拟时钟联动。I8 的请求在途后改变窗口、锁定等六个场景均复现错误上滑。I9 同样六例重新采样后全部跳过 | 16 项测试、47 个场景通过。覆盖 2 秒和 250 毫秒两侧、过早或未来时间、过期、错号、缺失、否决后重新申请及执行失败。确认格式错误直接失败退出 | 零新增启动。I9 重试与异常边界为主机模拟，实机验收另记 |
| 21:04–21:10 · I9b · M1-06、07、12 | 在同一台有缓存的 NAS 重载 I9，核对包内与代码 14 份输入一致，执行 start.sh --check。准备约 72 秒，Android 启动后 105 秒首次上滑即到达桌面，262 秒复拍、264 秒再验。双 Zygote 684、510，SystemServer 750、SystemUI 1378、Launcher3 1584 与启动记录和首次身份一致。两次非黑桌面、原始开机及动画属性、阶段 1000、亮屏解锁和双焦点通过 | 主实例峰值 500 个任务、1056964608 字节，内存限额事件 4665 次。辅助容器峰值 6 个任务、12013568 字节，无内存限额。两组均无任务上限事件、OOM 或 kill。另有 27 个 PID 记录致命异常，防火墙类型拒绝、签名验证 0 仍在 | 集成第 18 次，完整累计 28 次。Docker 健康、最终存活和回收通过，退出 0。两个容器及 cgroup、卷、管道、BinderFS 已回收。私有证据移出交付目录，复核校验表和桌面截图，下一步验证普通入口 |
| 21:08–21:10 · M1-07、12 · 主机 | 增加否决后重新申请的联动回归，再次执行锁定清单、lint、Debug 和 sanitizers | 256 项 Python 中 253 项通过，3 项缺私有输入跳过。2 项 C++ 在两个预设均通过。公开合计 255 项通过 | 零新增启动。保留前次测试数，测试矩阵按 16 项桌面上滑与回执用例更新 |
| 21:10–21:24 · I9c · M1-06、07、12 | Mac 前台入口运行 I9 包内 start.sh。准备约 31 秒，Android 启动后 55 秒到 Launcher3。原双 Zygote 531、461，SystemServer 561、SystemUI 1021 和 Launcher3 1260。首次上滑成功，窗口与 Docker 健康通过。辅助容器无健康字段，单独检查其存活和配置。两者均断网且匹配同一镜像 | 执行 Ctrl+C 后退出 0。主实例峰值 491 个任务、1056964608 字节，内存限额事件 195 次。辅助容器峰值 6 个任务、10342400 字节，无内存限额。两侧无任务上限、OOM 或 kill 事件。I9 三轮均首次上滑成功，重试仅有主机模拟 | 集成第 19 次，完整累计 29 次。21:24 复核两个容器及 cgroup、临时卷、BinderFS、管道及工作目录均已回收。启动器校验表通过，已保留归档与旧版。未保留测试实例 |
| 21:26 收到复核结果 · M1-07、08、12 · 独立主机对照 | 复审者使用已提交脚本、管道、模拟属性和虚拟时钟对比 I8 与 I9。I8 第二次上滑反例复现，I9 相同时序只执行第一次。三个请求序号各七种前台变化共 21 组均否决，延迟 6 秒或过期确认均跳过，三次无效后无第四次 | 16 项上滑与回执测试的 47 个场景及另 143 组桌面状态模拟通过。模拟在确认后 5 毫秒才切换到桌面时，已确认的输入仍可能执行。上述时序为模拟结果，未测实机发生率 | 零新增启动。沿用 I9 三轮实机结果，独立复核未访问 NAS。总计数不变，保留采样和输入间隔限制 |
| 21:27–21:28 · M1-12 · CI 与主机对照 | Linux 公开检查在回收前最后一次健康查询的失败用例误报通过。macOS 系统 Bash 3.2 正常，使用同一测试和 Bash 5.2.37 复现。EXIT 处理中的 Docker 模拟函数先打印健康值，再用不带参数的 return 返回，未按预期报错 | 临时对照将模拟函数改为显式返回 1 或 0，两种 Bash 均能拒绝失败查询及已停止的实例，正常查询仍通过。真实启动器按外部命令退出码核对，镜像未变 | 零新增启动。修正模拟脚本，保留全部失败、退出码和清理断言后复验 |
| 21:28–21:30 · M1-12 · 主机复核 | 两次 Linux CI 均只有同一查询模拟失败。仅改测试，显式模拟退出状态，增加最终存活证据缺失的错误断言。Bash 3.2.57 和 5.2.37 分别通过七项回收测试。另以外部命令输出健康值但退出 23，两种 Bash 都拒绝通过并依序清理。在临时脚本中去掉退出码判断，测试均能检出 | 锁定清单、lint、Debug、sanitizers 通过。256 项 Python 中 253 项通过，3 项缺私有输入跳过。2 项 C++ 通过，公开合计 255 项 | 零新增启动。启动器、归档、桌面镜像未改，I9 三轮验收仍适用。最新远程检查以 PR 对应提交为准 |

## 2026-12-17 · M1-03 服务就绪与应用绑定

| 时间与环境 | 方法和结果 | 计数及恢复 |
|---|---|---|
| 01:55 · I9a、I9b 归档复核 | 逐 PID 对照系统启动、Java 致命异常、异常栈与 Binder 审计。两轮 25、27 个 Java 异常 PID 全部在 ActivityThread.attach 中取得空 IActivityManager，各有两次 activity 查询被拒。原 SystemServer 的网络管理初始化在 r2 第 497 行收到 INetd 的 UnsupportedOperationException。两个故障位置不同 | 只读复核，零新增。完整冷启动 29 次，分阶段 37 轮。按原版 r2 方法与本轮空白包快照分别验证 |
| 01:57–02:02 · I10a · I9 对照 | 沿用 I9 镜像，检查入口增加空白包快照、目录、系统服务属主和事件采样。55 秒进入桌面、208 秒复拍。原 SystemServer 556 持有 activity、network_management、netstats、connectivity，仍在 setFirewallEnabled 失败。25 个 Java 致命异常 PID 均有 attach 空引用和两次拒绝，另一个较晚的拒绝 PID 未采到异常。原生 MediaProvider 子进程因 /mnt/pass_through/0 缺父目录收到 SIGABRT，I9a、I9b 另各有一次同类错误，原计数仅覆盖 Java。首次额外 DNS 属主查询用 root 被拒，未作通过判据 | 检查退出 0，主实例与辅助峰值 493、6 个任务，主实例触及内存限额，任务限额和 OOM 为 0。已核对容器、卷、BinderFS、管道及 cgroup 回收。完整冷启动 30 次，集成 20 次，分阶段 37 轮。 |
| 02:40–02:57 · macOS · M1-03 · 网络管理主机对照与打包准备 | 生成器前测缺模块失败，加入精确初始防火墙调用的离线处理后两项回归通过。候选增量编译通过，只移植 prepareNativeDaemon 到固定摘要的原始 class。首次 R8 因候选 JAR 相对路径错误未打包，改绝对路径重试。r2 编译输入包含新增 Files.readString 和 Path.of API | 仅主机及产物准备，运行时与独立行为对照仍待验收。完整冷启动 30 次，集成 20 次，分阶段 37 轮，均无新增 |
| 02:52–02:59 · macOS、NAS · M1-03 · 网络候选构建与独立方法对照 | R8 以绝对路径重试成功，DEX 26538780 字节。相对 I9 合并 class 包只改 prepareNativeDaemon，安装包非 DEX 内容一致。独立 JVM 11 项共 250 个场景通过，覆盖初始及清空后非空状态、身份、网络、前后异常及成功路径。NAS 未启动副本只替换 services.jar 后提交独立候选镜像，校验导出和配置后回收 | 候选镜像 7e8e5266d416，服务包 SHA-256 8f3d39e460dc88e8c543ec2aad15055e3c513ee39a56156f61e8171b6d966750。首次 lint 缺 clang-format，加载项目 LLVM 后重试。完整冷启动 30 次，集成 20 次，分阶段 37 轮，此构建无新增 |
| 02:58–02:59 · I10b · M1-03 · 网络单项冷启动 | 单项候选 7e8e5266d416 的原 SystemServer 585 在 prepareNativeDaemon 保留离线防火墙拒绝告警，MakeNetworkManagementServiceReady 返回。双 Zygote 478、549，SystemUI 1050、Launcher3 1253，启动器记录 ready。随后系统用户检查入口第 262 行失败，未完成桌面采样、原进程末次复核及网络服务验收 | 退出 1。主实例峰值 497 个任务、1056964608 字节，内存限额事件 122 次，任务限额、OOM 和 kill 为 0。辅助实例峰值 6 个任务、12242944 字节。已复核两个容器及精确 cgroup、临时卷、BinderFS 和管道均无残留，仅留私有证据。完整冷启动 31 次，集成 21 次，分阶段 37 轮。下一步记录检查命令和错误码，复验同一候选 |
| 03:13–03:17 · I10c · M1-03 · 网络单项复验 | 同一候选 7e8e5266d416，严格健康检查仅增加 Shell 跟踪。原双 Zygote 457、553，SystemServer 591，SystemUI 1065、Launcher3 1277。61 秒首次桌面并截图，214 秒复拍截图，216 秒末次检查通过。防火墙真实拒绝告警保留，网络管理就绪返回，四项 Framework 服务在采样时归原系统进程。两次网络快照相同，dump 的 INetd.isAlive 仍返回不支持，root 查询 DNS 被拒不能判定缺失。其他应用崩溃及媒体父目录缺失仍待单项修复 | 退出 0。主实例峰值 498 个任务、1056964608 字节，内存限额事件 1125 次，辅助峰值 6 个任务、12828672 字节，任务限额、OOM 和 kill 均为 0。精确复核两容器、临时卷、BinderFS、两个 cgroup、管道与运行配置全部回收，仅保留私有证据。完整冷启动 32 次，集成 22 次，分阶段 37 轮。 |
| 13:36–15:06 · NAS · M1-03 · 应用候选增量构建 | 前序尝试定位编译输入与工作路径，完成 servicemanager、installd 的重编重链。打包初次因层差异检查未计入父目录失败。重用已校验的二进制，按原层权限打包并回读，差异仅三份文件及父目录记录。候选 f38554c47e11 保留 I10c 网络服务包，镜像配置一致 | 零新增启动。暂存容器已回收。私有工作区保留中间产物及候选 |
| 15:07–15:09 · I10d · M1-03 · 应用候选首轮 | 原 SystemServer 615 保留防火墙拒绝并完成网络管理就绪。SystemUI 和 Launcher3 启动。5 个电话、SE、网络栈 PID 仍在 attach 时取到空对象，追到打包源遗漏对应 ServiceManager 入口。联系人组和搜索框通过 attach 后，分别在 `permission_checker` 和 `appwidget` 查询被拒后崩溃。未观察到媒体父目录中止，尚未取得媒体流程成功证据。线程创建失败后原 SystemServer 退出，后续重启遇到 DNS 单次初始化保护，前台检查超时 | 退出 1。主实例任务峰值 504，任务限额事件 2，内存峰值 1056964608 字节、限额事件 278，OOM 和 kill 均为 0。辅助峰值 6 个任务、12623872 字节。容器、临时卷、BinderFS、cgroup 及管道已复核回收。完整冷启动 33 次，集成 23 次，分阶段 37 轮。 |
| 15:18 前 · M1-03 · 主机对照与打包 | 新增联系人和搜索框的已发布依赖测试，修改前失败、修改后通过。独立 Agent 用 I10c 的 133 行快照验证 16 组、29 个目标目录及 91 个其他 UID 拒绝。核实旧审计后缀使 SystemUI 回执解析失败，修复后兼容。生成与编译 Access 和 ServiceManager，核对二进制导出与依赖。首个打包副本的新旧文件等大小且时间戳相同，层差异为空。改用实际打包时间戳，回读字节与原权限，得到只更换 servicemanager 的候选 f91e0d27e539 | 20 项本地定向测试及 31 项独立检查通过。公开检查的 289 项 Python 通过 286、预期跳过 3，C++ 2 项和 sanitizers 2 项通过。暂存容器均已回收，零新增启动 |
| 15:18–15:20 · I10e · M1-03 · 系统 UID 绑定复验 | 原 SystemServer 557 网络管理就绪返回，电话、SE 和网络栈经完整包身份取得 `activity`。采集的故障日志中 attach 空引用及早期媒体目录中止均为 0。网络栈 4 个 PID 取得 activity 后在 INetd 版本查询前因 netd 查找被拒而退出。第 5 个网络栈 PID 与原 SystemServer 线程创建失败，SystemUI 随后报告 DeadSystemException。本轮尚未等到开机完成或验证联系人、搜索框及媒体启动 | 退出 1。主实例任务峰值 504、限额事件 2，内存峰值 707006464 字节且无限额或 OOM，辅助峰值 6 个任务、7102464 字节。采样达 493 个任务时原 SystemServer 有 181 线程。两容器、卷、BinderFS、cgroup 及管道已回收。完整冷启动 34 次，集成 24 次，分阶段 37 轮。 |
| I10c · DNS 属主只读复核 | 将两份 UID 1000 的查询结果与同轮 init 记录、Binder 审计和解析器启动日志交叉核对。netd 与 dnsresolver 两次查询均指向原 DNS 进程 388，两项各只有一次允许注册。root 无法查询 DNS 符合该实例规则 | 零新增启动。归属结论限 I10c，未覆盖应用修复候选的运行时 |
| 15:25–15:27 · I10f · M1-03 · 网络栈查 netd | 按 r2 的 NetworkStackConnector 构造函数补充已发布 netd 查询，只给 UID 1073 的完整包组。定向回归 30 项通过，候选 aa6ce5b324f6 只替换 servicemanager。原 SystemServer 525 完成网络管理就绪，网络栈取得 netd 后进入 TetheringService。三个 PID 随后因 dnsresolver 查询没拿到句柄而崩溃。Framework 报 Lost network stack，原 SystemServer 退出。该轮仍未到达开机完成 | 退出 1。主实例任务峰值 485、内存峰值 653217792 字节，辅助峰值 6 个任务、7823360 字节。两侧均无任务限额、内存限额、OOM 或 kill。容器、卷、BinderFS、cgroup 和管道已回收。完整冷启动 35 次，集成 25 次，分阶段 37 轮。 |
| 15:31–15:33 · I10g · M1-03 · 网络栈查解析器 | r2 TetheringDependencies 需要 DNS 解析器，已发布查询仅给同一完整包组。候选 941bf9cc2aeb 只替换 servicemanager。原 SystemServer 532 完成网络管理就绪，三个网络栈 PID 取得所需句柄后在 Tethering.java 第 487 行注册 INetd 回调时遇到 SecurityException，随后原 SystemServer 因 Lost network stack 退出。旧测试仍要求该组无 DNS 句柄，改为核查精确组和负例，30 项定向检查通过 | 退出 1。主实例任务峰值 492、内存峰值 678891520 字节，辅助峰值 6 个任务、8044544 字节。两侧任务和内存限额事件、OOM 及 kill 均为 0。临时容器、卷、BinderFS、cgroup 和管道已回收。完整冷启动 36 次，集成 26 次，分阶段 37 轮。 |
| 15:42–15:52 · M1-03 · 回调对照及打包 | 确认 r2 原版登记调用接受网络栈权限，离线 DNS 探针只扩展 UID 1073 的登记操作，保留对象校验、原版 EventReporter 和其他事务的拒绝。旧策略的 1073 前测按预期失败，修改后两个编译模式的身份边界通过。NAS 用 r2 规则和镜像库重链，核对 CFI、依赖、导出、权属和回读，候选 f81baaa13dc3 仅替换 cm17-offline-dns | 零新增启动。暂存容器未启动并已回收。配置 JDK 与正确 LLVM 后 290 项 Python 通过 287、私有应用库跳过 3，C++ 与 sanitizers 各通过 2 项。 |
| 15:51–15:54 · I10h · M1-03 · 网络栈回调与线程容量 | 原离线 DNS 进程 391 发布 netd 和 dnsresolver，真实网络栈 PID 1119 以 UID 1073 取得两项句柄并成功登记为第四个监听者。原 SystemServer 596 在 DropBoxManagerService.scheduleTrim 第 242 行启动线程时收到 EAGAIN 后退出。电话进程收到 DeadSystemException，替代 SystemServer 后续触发 r2 DNS 一次性保护。未到自然开机属性，联系人、搜索框和 MediaProvider 无完整成功证据 | 退出 1。主实例达 504 个任务，出现 3 次任务上限事件。内存峰值 1056964608 字节、限额事件 2101 次，OOM 及 kill 均为 0。辅助容器峰值 6 个任务、11059200 字节。已独立复核容器、卷、BinderFS、cgroup 及管道回收。完整冷启动 37 次，集成 27 次，分阶段 37 轮。 |
| 16:21–16:23 · I10i · M1-03 · DropBox 合并修剪 | 安装态开关表没有 `optimize_dropbox_db_trim`。只对空白离线副本使用 r2 的合并调度，修剪、观察者注册和销毁共用判断。候选 e0d9f3d0d2c2 只变更 DropBox 服务 class，安装包只变更 `classes.dex`。真实网络栈 PID 1113 再次完成回调登记，原 SystemServer 589 越过 DropBox 故障并完成阶段 1000。最早的线程创建失败出现在原 Launcher3 PID 1244，随后其替代进程、ExternalStorage、KeyChain 及原 SystemServer 589 的 TID 1024 也失败。未通过桌面前台检查 | 退出 1。主实例峰值 504 个任务、6 次任务上限事件，内存峰值 1056964608 字节、1704 次内存上限事件，OOM 及 kill 均为 0。辅助峰值 6 个任务、8298496 字节。已独立复核两容器、卷、BinderFS、cgroup 及管道回收。完整冷启动 38 次，集成 28 次，分阶段 37 轮。 |
| 16:32–16:35 · I10j · M1-03 · 广播队列并发对照 | 同版 r2 源码确认两条普通队列外可使用一条紧急队列。只替换启动脚本，将两项配置设为普通 1、额外紧急 0，并在双 Zygote 前读回。原 SystemServer 599 完成网络管理就绪，网络栈 PID 1103 登记为第四个监听者。496 任务采样时 SystemUI 和 Settings 已分别有 62、32 线程，Settings 由 FallbackHome 启动。随后原 SystemUI 1061 开启 AudioPortEventHandler 线程失败，原 SystemServer 在 ActivityManagerService.addErrorToDropBox 记录该崩溃时也失败并退出。未到自然开机完成 | 退出 1。主实例峰值 504 个任务、2 次任务上限事件，内存峰值 1056964608 字节、870 次内存上限事件，OOM 及 kill 均为 0。辅助峰值 6 个任务、5763072 字节。复核两容器、卷、BinderFS、cgroup 及管道回收。完整冷启动 39 次，集成 29 次，分阶段 37 轮。单队列未解除启动峰值，后续从 I10i 重新作单因素对照。 |
| 16:36 · M1-03 · DropBox 独立 JVM 对照 | 从锁定 r2 提取真实调度与修剪方法，使用临时文件验证 65 次通知合并、配额重读、精确订阅和销毁前取消。原开关开启与候选行为一致。两者均复现旧任务覆盖新配额失效时间戳、已投递通知在销毁后仍可排队的边界。反汇编核对三处共用守卫，固定摘要及已有输出的拒绝通过。守卫用 UID 和只读属性选择分支，真实隔离与原进程身份另由运行时核对 | 启动零新增。宿主使用替代的 Handler、设置通知、时钟与 StatFs，未覆盖安装态 ART 和运行余量。 |
| 16:39–16:42 · I10k · M1-03 · r2 低内存配置对照 | 从 I10i 只替换启动脚本。在双 Zygote 启动前验证 `ro.config.low_ram` 原为空，再设为 `true` 并读回。原 SystemServer 599、SystemUI 1078 和 Launcher3 1277 均启动，真实网络栈 PID 1116 再次成功登记回调。SystemUI 最早记录线程创建失败，Launcher3 和原 SystemServer 随后也失败，自然开机完成检查超时。低内存配置未纳入启动默认配置 | 退出 1。主实例峰值 504 个任务、4 次任务上限事件，内存峰值 1056964608 字节、45 次内存上限事件，OOM 及 kill 均为 0。辅助峰值 6 个任务、5488640 字节。SSH 恢复后独立复核两容器、卷、BinderFS、cgroup 及管道回收。完整冷启动 40 次，集成 30 次，分阶段 37 轮。 |
| 16:43–16:54 · M1-03 · netd 存活事务主机对照 | 独立测试者核对锁定 r2 权限与 Framework 的原 dump。离线 DNS 副本只增加 `isAlive`，支持系统与网络栈两个已知 UID，不调用独立探针中缺少的权限服务。普通监听器保留原规则。身份回归先失败后通过，主机模拟逐项验证离线 DNS 的剩余 108 项拒绝及普通模式的 109 项拒绝。ASan、UBSan 下两种分派模拟通过 | 291 项 Python 中通过 288 项、私有应用库预期跳过 3 项。Debug 与 sanitizers 各通过 2 项。首次 NAS 连接在建立会话前超时，增量构建和 Android 启动均零新增。 |
| 16:57 · M1-03 · netd 存活事务增量构建 | NAS 连接恢复后复核 I10k 回收。用 r2 规则完成普通监听器目标端语法检查，编译并重链离线 DNS 助手，CFI、动态依赖和导出一致。候选 3c75556b6623 以 I10i 为基线，仅替换离线 DNS 助手，核对原属主、权限和实际字节 | 暂存容器未启动并已回收。Android 零新增启动，真实网络管理 dump 待复验。 |
| 16:58 · I10l · M1-03 · 冷启动准备 | 原监督脚本已含健康检查观测，第一次插入网络采样时没有匹配该版本的检查入口。改为在确认资源和桌面后、取显示 ID 前读取，末次采样仍在 150 秒复拍后；保留原有验收 | 预检中止，无 Docker 启动和资源分配，冷启动零新增。 |
| 16:59–17:02 · I10l · M1-03 · 网络存活实测 | 候选 3c75556b6623 在 228 个任务时，由真实 `network_management` 调用原 SystemServer 607 的 dump，输出唯一的 `Netd service status: alive`。原 SystemUI 1070 和 Launcher3 1310 已启动，自然开机完成检查超时，未到桌面及末次网络采样 | 退出 1。主实例峰值 504 个任务、2 次任务上限事件，内存峰值 996614144 字节，内存限额、OOM 及 kill 均为 0。辅助峰值 6 个任务、10944512 字节。启动器报告回收，独立资源和线程记录待回读。完整冷启动 41 次，集成 31 次，分阶段 37 轮。 |
| 17:05–17:10 · I10l · 证据回读 | 两种 SSH 方式间歇超时。恢复后从 NAS 独立核对两容器、私有卷、BinderFS 挂载、两个 cgroup、管道及临时配置均已回收。轮询记录没有采到 480 个及以上的任务，内核记录的峰值仍为 504。会话在传回完整崩溃摘要前断开 | 只读复核，冷启动零新增。暂不归因至具体线程，保留原启动报告及缺采样的事实。 |
| 17:08–17:11 · M1-03 · 任务压力采样主机对照 | 旧采样器只在即时任务达到阈值时保存线程，并在两个阈值都采到后停止。新诊断用内核峰值和限额计数触发采样，在高占用时缩短轮询间隔，同时记录快照前后任务数、采到的线程数和进程启动时刻。5 项本地模拟通过，涵盖瞬时越过阈值、达到阈值后出现拒绝、计数异常及同名范围与 PID 校验 | 冷启动零新增。脚本留在私有工作区。线程清单是分时读数，未采到峰值时不能从事后快照重建。 |
| 17:11–17:14 · I10m · 采样复现准备 | 保留 I10l 镜像、验收入口及早期网络采样，只替换宿主观察器。多次 SSH 在连接或交换标识时超时，未到远端启动入口 | 准备轮冷启动零新增，复用同一备妥输入。 |
| 17:18–17:21 · I10l · 崩溃栈复核 | 回读原 Launcher3 1310 的 TID 1356，记录 `pthread_create` 和 C++ 线程构造失败。27 毫秒后，原 SystemServer 607 的 `android.bg` 线程在 `ThemeStateManager.reevaluateSystemTheme` 启动执行器时同样失败。保存日志未出现 `attachApplication` 空引用或媒体目录准备失败 | 冷启动零新增。已核对当轮的直接故障位置，线程峰值总构成仍缺采样。 |
| 17:13–17:24 · M1-03 · 快捷方式执行器主机对照 | 锁定 r2 为每个 `ShortcutPackageItem` 创建位图执行器。独立 JVM 用原版重现未排入位图时保存 XML 仍创建线程且线程创建失败向上传播。候选仅在空白离线系统进程中跳过首次位图入队前的无工作等待。队列已取走但写入仍在途、已中断调用、写入和调度失败走原路径。原版及候选各通过 12 项行为测试，并用仅查队列是否为空的反例复现提前保存 | 冷启动零新增。3 项源变换回归通过。统一检查 294 项 Python 中 291 项通过、3 项缺私有输入跳过，Debug 和 sanitizers 各通过 2 项。首次校验曾因本机 SDK 头文件路径失败，修正测试进程环境后通过。 |
| 17:16–17:23 · M1-03 · 快捷方式服务包增量构建 | r2 原版与候选均用同版输入库编译。仅移植两个方法、一项私有状态和一项条件判断。比较原有指令及异常处理顺序，合并包只有 `ShortcutBitmapSaver` 主 class 改变，安装包只有 `classes.dex` 改变。服务包 SHA-256 `4be8cf675f419c27c4175909516e109401665fab336a2883ee102ebec2d1e584` | 冷启动零新增，产物留在私有工作区。尚未用候选测得主实例任务峰值，也未验证 I10l 对应的主题初始化路径。 |
| 17:20–17:27 · I10m · 任务峰值复现 | 沿用 I10l 镜像和启动条件，只换宿主采样器。限额事件发生时，快照前后均为 504 个任务，读取 504 个线程名称且无读取失败。原 SystemServer 176、SystemUI 65、Settings 29、Launcher3 29、SurfaceFlinger 和 PermissionController 各 25 个。Settings 由 FallbackHome 启动。Launcher3、Settings、原 SystemServer 依次创建线程失败，原系统进程随后退出。自然开机完成检查超时，未取得早期网络结果 | 退出 1。主实例峰值 504，3 次任务上限事件，内存峰值 1056964608 字节、6989 次内存限额事件，OOM 和 kill 均为 0。工具容器峰值 6 个任务、12013568 字节。独立核对两容器、临时卷、BinderFS、cgroup 及管道均已回收。完整冷启动 42 次，集成 32 次，分阶段 37 轮。 |
| 17:27–17:30 · I10n · 快捷方式候选组装 | 用已核验的原服务包重建传输差分，核对新包摘要，与 I10l 镜像中取出的原包比较。安装后回读二进制及权属，镜像差异限 `services.jar`，候选 4451f2ff8fbd | 未启动的暂存容器已回收，冷启动零新增。 |
| 17:30–17:35 · I10n · 快捷方式候选冷启动 | 保留 I10m 的启动及观测条件。原 SystemServer 650 在 282 个任务时完成早期网络 dump，报告 netd 存活，SystemUI 1142 和 Launcher3 1337 均启动。自然开机完成检查超时，未到桌面和网络末次验收 | 退出 1。主实例峰值 504、任务上限事件 3 次、内存峰值 1056964608 字节、内存限额事件 51 次，OOM 和 kill 均为 0。工具副本峰值 6 个任务、12066816 字节。独立核对两容器、卷、BinderFS、cgroup 和管道回收。完整冷启动 43 次，集成 33 次，分阶段 37 轮。 |
| 17:32–17:36 · I10o · 图形工作线程对照准备 | 在 I10m 的 504 个任务快照中，SystemUI、Settings、Launcher3、SurfaceFlinger 和动画进程均有 `Thread<00>`、`Thread<01>`。锁定 SwiftShader 源码确认配置数直接传给 Marl 调度器，线程名与源码一致。准备仅把镜像内 `ThreadCount` 从 2 改为 1，保留图形后端和验收入口 | 主机配置差分为一字节。首次组装连接在 SSH 交换标识前超时，冷启动零新增。 |
| 17:37–17:38 · I10o · 单工作线程组装 | 以 I10n 为基线，只替换 `/SwiftShader.ini` 的一个字节。核对原配置摘要、属主与模式、安装回读和 Docker 差异。候选 54cbde07d414 | 暂存容器未启动且已回收，冷启动零新增。 |
| 17:39–17:43 · I10o · 单工作线程冷启动 | 原 SystemServer 647 在 254 个任务时完成早期网络 dump。峰值快照实读 504 个线程名，无读取失败。SystemUI、Launcher3、Settings、SurfaceFlinger 和动画进程都只见 `Thread<00>`。原 SystemServer 随后退出，自然开机检查超时，未到桌面和网络末次验收 | 退出 1。主实例峰值 504、4 次任务上限事件，内存峰值 1023111168 字节，内存限额事件、OOM 和 kill 均为 0。工具容器峰值 6 个任务、7475200 字节。独立核对两容器、卷、BinderFS、cgroup 和管道回收。完整冷启动 44 次，集成 34 次，分阶段 37 轮。单工作线程未进入默认配置。 |
| 17:47–17:48 · I10p · JIT 对照组装 | 从 I10n 恢复原渲染配置，只在双 Zygote 启动前增加 r2 ART 的 JIT 关闭选项和属性回读。校验脚本摘要、安装权属和镜像差异，候选 71dd391337bc | 暂存容器未启动且已回收。对照用于区分任务开销，默认配置保留 JIT。完整冷启动 44 次、集成 34 次、分阶段 37 轮，组装零新增。 |
| 17:49–17:54 · I10p · JIT 单因素冷启动 | 私有挂载与配额检查通过，原双 Zygote、SystemServer 1014、SystemUI 1850 和 Launcher3 2028 均有启动记录。峰值快照前后均为 504 个任务，采到 504 个线程名，其中 JIT 工作线程 9 个、Profile Saver 7 个。主 cgroup 在自然桌面检查期间消失，未完成早期及末次网络采样或桌面验收 | 退出 1。主实例峰值 504、实读至少 5 次任务上限事件。主 cgroup 提前消失，未取得最终内存事件或 Android 崩溃栈。工具副本峰值 7 个任务、13398016 字节，任务限额和 OOM 均为 0。SSH 恢复后独立核对容器、卷、BinderFS、cgroup 及管道均已回收。完整冷启动 45 次、集成 35 次、分阶段 37 轮。 |
| 17:50–17:58 · M1-03 · ART 工作线程复核 | 同版 ART 在需要保存运行配置时仍可创建 JIT 工作池。I10m 的完整峰值快照中有 10 个 JIT 工作线程和 8 个堆分析监听线程，I10p 仍有 9 个和 8 个。源码另有复用 SignalCatcher 的开关，安装态能否启用未验收 | 冷启动零新增。单独关闭 JIT 编译未形成预期去线程对照。下一轮恢复原 JIT 配置，用只关闭 Perfetto HPROF 的私有诊断对照核对因果关系，默认配置保持原样。 |
| 17:52–17:57 · M1-03 · macOS 回归 | 首次采用了不兼容的 C++ SDK 头搜索路径，第二次发现未选本机 JDK。用项目 LLVM 和 JDK 17 换用正确进程环境后，统一 lint、Debug 2 项和 Python 294 项中 291 项通过，3 项缺私有输入跳过。sanitizers 2 项通过 | 无 Android 启动，复验既有主机改动，不能补足 I10p 的末次存活和退出原因。 |
| 17:59–18:00 · I10q · 堆分析监听对照组装 | 从 I10n 保留原 JIT 和渲染配置，仅在双 Zygote 前设置并回读 r2 的 Perfetto HPROF 属性。核对安装内容、属主和 Docker 镜像差异，候选 a34482157c6a | 未启动的暂存容器已回收。只用于诊断，每轮原配额和验收要求不变，组装冷启动零新增。 |
| 18:01–18:04 · I10q · 堆分析监听单项冷启动 | 原 SystemServer 608 在 225 个任务时报告 netd 存活，SystemUI 1104 和 Launcher3 1326 均启动。所有峰值附近快照中堆分析监听线程为 0，499 个任务的完整快照仍有 10 个 JIT 工作线程、7 个 Profile Saver。Launcher3 首先创建线程失败，2 毫秒后原 SystemServer 的 Binder 线程也创建线程失败并记录致命异常。自然开机完成检查超时 | 退出 1。主实例峰值 504、任务上限事件 2 次、内存峰值 1056964608 字节、内存限额事件 247 次，OOM 和 kill 均为 0。工具副本峰值 6 个任务、13053952 字节。生命周期记录显示回收阶段两容器被明确停止。独立核对容器、卷、BinderFS、cgroup 及管道均已回收。完整冷启动 46 次、集成 36 次、分阶段 37 轮。堆分析对照未纳入默认配置。 |
| 18:05–18:06 · I10r · 叠加对照组装 | 从 I10q 只把 SwiftShader 工作线程数由 2 改为 1，保留原 JIT 和 I10q 的堆分析诊断开关。校验配置摘要、文件权属、安装回读及镜像差异，候选 d0c53388fe20 | 首次 SSH 直连超时，经既有代理完成组装。暂存容器未启动且已回收，冷启动零新增。验收入口及资源限制不变。 |
| 18:06–18:09 · I10r · 叠加冷启动 | 原 SystemServer 551 在 236 个任务时报告 netd 存活。五个图形进程各只有一个 SwiftShader 工作线程，堆分析监听线程为 0。原 SystemUI 和原 SystemServer 均因线程创建失败记录致命异常，后者再次落在 AMS 的应用崩溃报告线程启动。自然开机完成检查超时 | 退出 1。主实例峰值 504、3 次任务上限事件、内存峰值 772947968 字节，内存限额和 OOM 均为 0。工具副本峰值 6 个任务、7548928 字节。独立核对容器、卷、BinderFS、cgroup 及管道均已回收。完整冷启动 47 次、集成 37 次、分阶段 37 轮。诊断选项不进入默认配置。 |
| 18:07–18:14 · M1-03 · 崩溃报告主机回归 | I10q 的 Launcher3 视图采集线程启动失败后，原 SystemServer 在为该应用异步写 DropBox 报告时触发同类错误。补测先因缺少恢复方法失败。在候选空白离线系统进程中，仅外部应用 crash 且原报告线程启动收到 EAGAIN 时，保留异常并将同一报告排到已有后台线程。其他失败或排队失败仍传播原异常 | 定向 JVM 8 项通过，含现有早期 WTF 与修剪行为。冷启动零新增。待同版字节码、独立复核和容器实测。此处理不能消除主实例的任务上限事件。 |
| 18:14–18:24 · M1-03 · 崩溃报告独立复核与增量打包 | 独立复核发现畸形 EAGAIN 文本可能误匹配，排队异常和告警异常可能覆盖原失败。补入反例先复现，再按同版 ART 大小格式和 Bionic 错误文本收窄判据。主机从锁定输入移植新增 helper 方法，默认变换与原 class 包逐字节一致，候选只新增异步报告调用。DEX 实际链接及校验通过，服务包 SHA-256 `f67b37ae6ede45d9f60461ddddfbefd29dc550783bc2e725132efa389cb19827` | 源码和拼接后的 helper 各通过 JVM 8 项。统一 lint、Debug 2 项和 Python 297 项中 294 项通过，3 项缺私有输入跳过。主机打包零新增启动，Android 实际排队、报告持久化和任务余量未验收。 |
| 18:24 起 · I10s · 修复候选传输准备 | 本机生成私有差分并重建出同摘要服务包。尝试经既有直连及代理传输，SSH 超时后未能读取有效接收回执 | 未发起镜像组装或冷启动，新增启动为零。沿用原隔离及配额，先核对回执与既有资源状态，避免重复组装和启动。累计完整冷启动 47 次、集成 37 次、分阶段 37 轮。 |
| 18:29–18:34 · I10s · NAS 传输和组装 | 经既有代理传输并回读核对差分摘要。以 I10r 为基线重建服务包，安装后核对内容、属主、权限和镜像差异。候选 9f96163a2e13，仅替换 services.jar | 暂存容器已回收，冷启动零新增。 |
| 19:00–19:02 · I10s · 候选冷启动 | 沿用原配额和独立空白数据。原 SystemServer 622 在 262 个任务时通过早期网络 dump。11:01:24.877 创建报告线程因 EAGAIN 失败后，候选将应用崩溃报告排入既有后台线程；DropBoxManagerService 同时收到一次 `system_app_crash`。约五秒后，用户 0 解锁路径调用 `IKeystoreAuthorization.onDeviceUnlocked` 被 Binder 审计拒绝（`allow=0`），原 SystemServer 在 `android.display` 线程因 `SecurityException` 记录致命异常。J27b 曾记录 TrustManagerService 的空通知在同接口被拒，本轮调用栈来自 LockSettingsService 的用户 0 解锁路径；现有 Binder 摘要未保存通知负载，无法判断两次拒绝是否同因。该 Keystore 异常与报告入队是两件独立事件。开机动画停止检查超时，未到桌面及末次网络验收。临时 `/data` 已随容器清理，未核实 DropBox 文件 | 退出 1。主实例峰值 504 个任务、4 次任务上限事件、内存峰值 1020846080 字节，内存限额事件、OOM 和 OOM kill 均为 0。工具副本峰值 6 个任务、12763136 字节，无任务限额或 OOM。独立核对两容器、临时卷、BinderFS、cgroup 和管道已回收。完整冷启动 48 次、集成 38 次、分阶段 37 轮。 |
| 21:57–22:00 · I10t · DropBox 文件补验 | 直连 NAS 传送私有启动脚本，复用 I10s 候选 9f96163a2e13、原配额和独立空白数据。失败清理前只检查 tmpfs 和条目元数据。双 Zygote 493、704 与原 SystemServer 795 启动，等待 `media.audio_flinger` 注册超时。留存审计中 audioserver 的注册请求获准，缺时间戳，无法与启动器超时对齐。回收前 `/data/system/dropbox` 尚未创建，未进入 I10s 的报告入队与用户解锁路径，也未取得早期网络 dump | 退出 1。清理前主实例任务峰值实读 217，期间监视器最高记录 223，两值不一致。任务限额事件 0，内存峰值 1056964608 字节、限额事件 159 次，OOM 和 OOM kill 为 0。工具副本峰值 6 个任务、13537280 字节。独立复核两容器、临时卷、BinderFS、cgroup 和管道回收。完整冷启动 49 次、集成 39 次、分阶段 37 轮。 |
| 22:01 · M1-03 · I10s Keystore 只读复核 | 原 SystemServer 首次通知命中空通知的拒绝码 6。随后软件 KeyMint 的回滚保护回退、密钥导入、用户初始化与解密均报告成功。解密成功约 1 ms 后，原进程在 LockSettingsService.unlockUserKeyIfUnsecured 调用 unlockKeystore，Binder 审计 `allow=0`，未出现第二条空通知拒绝码。同版 LockSettingsService 将派生密码传给该接口 | 已定位到 Binder 分派前，确切未通过的校验项仍缺运行态证据。I10t 仅观察到空白数据预检，未复现两次通知。零新增启动。 |
| 22:11–22:13 · I10u · DropBox 与 Keystore 复验 | 复用 I10s 候选和独立空白数据。原 SystemServer 621 在 234 个任务完成早期网络 dump，双 Zygote、SystemUI 和 Launcher3 启动。Binder 两次记录 `code=2 allow=0`。首次空通知返回拒绝码 6。用户 0 密钥随后导入、初始化和解密成功，LockSettingsService 发出派生密码通知，第二次拒绝导致原 SystemServer 在 `android.display` 线程抛出 `SecurityException`。清理前只读检查确认 /data 为 tmpfs，/data/system/dropbox 存在但没有 system_app_crash 文件。本轮没有观察到报告入队或 DropBoxManagerService 收到该标签。开机动画停止检查超时，未到桌面 | 退出 1。主实例配置上限 504、实读峰值 506 个任务、2 次任务上限事件、内存峰值 1056964608 字节、内存限额事件 314 次，OOM 和 OOM kill 均为 0。工具副本峰值 6 个任务、12742656 字节，无任务限额或 OOM。独立复核两容器、临时卷、BinderFS、cgroup 和管道回收。完整冷启动 50 次、集成 40 次、分阶段 37 轮。 |
| 22:23–22:44 · I10v · Binder 诊断增量构建 | 临时探针仅输出事务长度、固定头部匹配及调用条件。最初所选裁剪图没有 Binder 目标，编译前中止。直连与既有代理 SSH 均通过只读检查。随后定位 J29a 的独立缓存，核对原源码、模块规则、响应文件和原库摘要。补齐遗漏的诊断头文件后，重编一个 Binder 对象并重链私有库，SHA-256 `fcaf03dfe0dbc1035ebcf72085cf3e087ab9378f4fc1ba256c24d5a274d8a26d` | 1,189 个导出、9 个动态依赖及 SONAME 与原版一致。独立静态复核覆盖授权判定和密码比较边界，新增探针须显式开关与同步回复。受限构建单元已退出，冷启动零新增，累计仍为 50 次、集成 40 次、分阶段 37 轮。待只替换私有库组装并实测。 |
| 22:44–22:58 · I10v · 诊断镜像组装与恢复 | 首次封装进程在写出状态前结束，具体终止原因未核实。暂存容器保持 created，未启动 Android。首次回收检查误将 Docker 差异中的三个父目录条目视为额外改动，被检查拦截。修正检查后，核对容器归属、原镜像和私有库摘要，以独立后台进程恢复封装。候选 393e6dea1c27 的配置与基线一致，只新增私有 Binder 库所在层 | 恢复退出 0，暂存容器已删除，独立查询确认本任务无容器残留。新增冷启动 0 次，累计完整 50 次、集成 40 次、分阶段 37 轮。待沿用 I10u 运行器，以独立空白数据实测。 |
| 23:00 · I10v · 运行器准备 | 回读并核对 I10u 的运行器、任务监视器及 DropBox 元数据钩子摘要。首次准备将运行器中的任务目录引用数预期写为四处，实际为三处，断言在创建实验目录前拦截；核对原文件后修正 | 本次准备中止新增启动 0 次，无新增容器或卷。随后沿用同一候选重试准备。 |
| 23:00–23:04 · I10v · 诊断候选冷启动 | 候选 393e6dea1c27 使用原配额与独立空白数据，原 SystemServer 983 在 217 个任务完成早期网络 dump，双 Zygote、SystemUI 和 Launcher3 有启动记录。主 cgroup 在桌面验收前消失，生命周期记录显示 Android 自行退出 0，整轮检查退出 1。独立静态复核发现复用 recipe 仍从旧目录复制头文件，运行后核实编译副本摘要与本次探针不同，库中缺少探针标签和格式串。本轮无法定位解锁通知的拒绝条件，先前“诊断库构建通过”仅能证明旧输入编译和 ABI 检查通过 | 监视器记录峰值 504 个任务、至少 7 次任务上限事件。主 cgroup 提前消失，未取得末次内存事件、退出栈或 DropBox 元数据。工具副本峰值 5 个任务、12374016 字节，任务限额与 OOM 为 0，生命周期未见 OOM 事件。独立核对两容器、临时卷、BinderFS、cgroup 和管道已回收。完整冷启动 51 次、集成 41 次、分阶段 37 轮。修正实际输入路径并增加编译副本摘要及库内探针标记检查后复验。 |
| 23:09–23:16 · I10v · 修正输入并重新封装 | 精确绑定本次头文件路径，编译前核对实际暂存副本摘要。单个 Binder 对象增量编译与重链成功，库 SHA-256 `af8addf1fe7def594a90b718b1cf2bd43a775278a611dcc3dbfe91b376caacbe`，同时包含探针标签和格式串，1,189 个导出、9 个依赖及 SONAME 与基线一致。后续脚本补入补丁路径的摘要绑定。首次封装准备因传输文件名与启动器预期不一致中止，未创建容器；补齐文件后封装成功。候选 fde913b48936 回读库内容、属主与权限一致，镜像配置及基础层关系通过 | 增量构建单元已退出，暂存容器已回收。新增冷启动 0 次，累计完整 51 次、集成 41 次、分阶段 37 轮。本机共运行 297 项公开测试，其中 294 项通过、3 项缺私有输入跳过，debug 与 sanitizers 各两项 CTest 通过。首次本机检查缺 clang-format，显式配置 LLVM 后仍有 C++ 头文件错误，最终同时指定 CC、CXX 和 JAVA_HOME 后通过。 |
| 23:17–23:19 · I10v · 修正候选第二次冷启动 | 候选 fde913b48936 沿用 I10u 运行器、原配额和另一份空白数据。原 SystemServer 618 在 263 个任务通过早期网络 dump。Launcher3 先发生 pthread_create EAGAIN，随后原系统进程的报告线程创建也失败，候选将报告交给现有后台线程，DropBoxManagerService 收到标签。清理前只读元数据核验 tmpfs 中存在一份 5,225 字节的 `system_app_crash` 文件。Binder 探针实得两次通知，132 字节空通知匹配并返回拒绝码 6；164 字节派生密码通知的环境、原进程身份、UID、同步回复和空对象数检查通过，32 与 64 字节前缀形态均未匹配，allow=0。原 SystemServer 在 android.display 的解锁路径抛出 SecurityException。开机动画停止等待超时，未进入桌面或末次网络验收 | 退出 1。主实例峰值 504 个任务、3 次任务上限事件、内存峰值 1056964608 字节、内存限额事件 343 次，OOM 与 OOM kill 均为 0。工具副本峰值 6 个任务、12800000 字节，无任务或内存限额与 OOM。独立核对两容器、临时卷、BinderFS、cgroup 和管道已回收。额外持续采集器准备时本轮已结束，未启动，不增加容器任务；探针来自清理前既有日志快照。报告内容未读取，具体未匹配的头部字段仍待细分。完整冷启动 52 次、集成 42 次、分阶段 37 轮。 |
| 23:37 · I10w · 派生通知字段诊断准备 | 将 I10v 的聚合探针拆成 policy/worksource、接口固定字段、user、数组声明长度及数据区长度的布尔检查。探针不读取或记录密码字节。macOS LLVM 对独立 helper 通过合成 Parcel 布局的编译和正反条件检查。经既有 SSH 只读执行器成功读取 NAS 构建配方，SSH 通道可用 | 新探针仅保存在本机私有工作区 `build/service17/i10w-tooling/`，尚未传输或编译，未组装镜像、未启动 Android。新增冷启动 0 次，累计完整 52 次、集成 42 次、分阶段 37 轮。后续需传输并校验输入摘要、增量构建和封装，再以独立空白数据实测字段结果。 |

## 2026-12-18 至 12-19 · M1-03 服务就绪与应用绑定

[Issue #8](https://github.com/dx2331lxz/cloudmobile/issues/8) · `codex/android17-service-recovery` · 基线 `0228f2196e2fdb6ddc9673cd973a5e7ef1237e86`。时间均为北京时间。沿用原隔离目录、断网、独立空白数据和合计 2 核、1 GiB、512 个任务的配额。

| 时间与任务 | 本轮方法 | 结果与开机位置 | 次数、恢复与下一步 |
|---|---|---|---|
| 14:47 前 · macOS 基线 | 指定 LLVM、JDK 17 和已核实的 r2 网络服务源码，运行 `build/venv/bin/python tools/check.py --lint` 及 sanitizers 预设 | Debug 与 sanitizers 各 2 项通过。Python 297 项中通过 294 项、缺私有应用库跳过 3 项。核对发现基础检查另加 11 项 r2 JVM 差分，已在[测试矩阵](../testing/README.md)区分两种计数 | 无 Android 启动，未改变开机位置 |
| 14:50、16:43–16:44 · I10w 诊断构建 | 预检原 NAS 任务目录、缓存和基线镜像。首次传输的归档多出文件，被清单检查拒绝，未写入任务目录。改用只含四个普通文件的归档，核对摘要后在受限单元重编一个 Binder 对象并重链。原补丁及授权逻辑保持不变 | 编译副本中两个头文件摘要分别为 `5c2da1f423d4` 和 `b7044a0f777d`。库 SHA-256 `f0e866c34b6bfcf899fff974d7e1c7cf7b12ee1ff7e3a46592411a4d9f8cdf9d`，有新探针标签和布尔格式串。1,189 个导出、动态依赖及 SONAME 与同版基线一致 | 构建单元已退出，冷启动零新增 |
| 16:47–16:48 · I10w 封装 | 在基线 `9f96163a2e13` 的未启动副本中只替换私有 Binder 库，核对回读、属主、模式、Docker 差异、镜像配置和基础层 | 候选 `5c2809bc87b9868b0d0604b0d8350cb62126653eef14a6fca2166ea2991769c9`。复核 I10u 的运行器、任务监视器及桌面验收脚本摘要 | 暂存容器已回收。封装新增启动 0 次，完整冷启动累计 52 次，集成 42 次，分阶段 37 轮 |
| 16:48–16:53 · I10w 首轮冷启动 | 候选 `5c2809bc87b9` 从空白数据执行 `bash run-i10l-observed.sh "$image" --check`。原双 Zygote 651、989，SystemServer 1089，SystemUI 1943，Launcher3 2146 有启动记录，原进程在 219 个任务时完成早期网络存活检查 | 主 cgroup 在桌面前消失，生命周期显示 Android 退出 0，验收退出 1。主实例配置 504 个任务，监视器实测峰值 506、至少 2 次限额事件。最接近峰值的分时快照从 506 降到 501，采到 501 个线程，原 SystemServer 176 个、SystemUI 62 个、Launcher3 31 个。缺末次内存事件、解锁分项、退出栈和 DropBox 元数据 | 工具副本峰值 6 个任务、12120064 字节，无任务或内存限额及 OOM 事件。独立复核两容器、临时卷、BinderFS、cgroup 和管道已回收。累计完整冷启动 53 次、集成 43 次、分阶段 37 轮。下轮将诊断采集提前到低负载时，保留最近一次完整的资源读数 |
| 16:54–17:01 · I10w 第二轮冷启动 | 同镜像和独立新数据。在宿主侧按主 cgroup 身份保留最近一次完整的峰值和事件读数，拟在早期网络检查通过后开始采集探针。原双 Zygote 686、1109，SystemServer 1213，SystemUI 1850，Launcher3 2049 均有启动记录 | 早期网络检查未返回成功，依赖该结果的探针采集未启动。主 cgroup 再次提前消失，Android 退出 0，桌面验收退出 1。最后完整采样为 504 个任务、4 次任务限额事件、内存峰值 1056964608 字节、内存限额事件 6367 次，采样时 OOM 和 OOM kill 均为 0。以上为消失前读数，缺少最终事件 | 工具副本峰值 6 个任务、10092544 字节，无任务或内存限额及 OOM。独立复核容器、卷、BinderFS、cgroup 和管道均已回收。累计完整冷启动 54 次、集成 44 次、分阶段 37 轮。下轮把探针采集触发条件改为已核验隔离的副本启动次 Zygote，保留原网络验收要求 |
| 17:00–17:03 · 启动器主机回归 | 在原运行器模拟主 cgroup 消失，确认只有失败提示，未保留最后一次完整资源采样。改为在检查模式的开机轮询中复核目录身份并保存数值，拒绝使用缺项或换组的后续读数 | 增加的失败用例在基线复现，新版在 macOS 自带 Bash 和 Homebrew Bash 各通过 8 项启动器测试。主组消失继续判失败，保留原回收顺序 | 无 Android 启动。NAS 的 I10w 使用原运行器及独立观察器，仓库启动器改动仅完成主机模拟 |
| 17:01–17:04 · I10w 第三轮 | 同候选与独立新数据，次 Zygote 启动后采集。原 SystemServer 651 在 248 个任务时通过早期网络检查。仅采到 132 字节空通知，头部及 user 检查通过，声明为空，返回拒绝码 6 | 主 cgroup 提前消失，Android 退出 0，验收退出 1，未取得派生通知或报告元数据。最后完整读数为 504 个任务、3 次限额事件，内存峰值 1056964608 字节、限额 501 次，采样时 OOM 和 kill 为 0，缺最终值 | 工具副本峰值 6 个任务、6946816 字节，无任务或内存限额及 OOM。独立核实容器、卷、BinderFS、cgroup 和管道回收。累计完整冷启动 55 次、集成 45 次、分阶段 37 轮 |
| 17:04–17:07 · 主机复验 | 运行 lint、Python、Debug 与 sanitizers，独立检查 Binder 模拟输入与离线 Keystore 既有路径 | Python 298 项中 295 项通过，3 项缺私有输入跳过。Debug 与 sanitizers 各 2 项通过。另做的 C++ 合成检查 3956 项通过。Rust 严格对照 11 项通过、1 项失败，既有离线补丁使用首次用户专用检查，非离线路径才调用原生 Unlock 权限检查。该差异未解决，未改授权逻辑 | 无 Android 启动。主机对照不能判定运行态派生通知形态 |
| 17:09–17:10 · I10x 封装 | 以 I10w 为基线，在独立镜像中关闭 ANGLE 并行编译和链接子任务，核实启动脚本身份和属性 | 候选 `a4abdaad519f3d670c91a93f781e28ecec4fc40ca679120b55ac96657f5acb25`。默认配置未改 | 暂存容器已删除，冷启动零新增 |
| 17:11–17:13 · I10x 冷启动 | 独立空白数据运行 `bash run-i10l-observed.sh "$image" --check`，加入仓库启动器的资源采样。原双 Zygote 507、604，SystemServer 640，SystemUI 1130，Launcher3 1356 有启动记录。原系统进程在 274 个任务时通过早期网络检查，只观察到空通知 | 工作线程减少，峰值仍为 504 个任务，3 次任务限额事件。内存峰值 1056964608 字节、限额 67 次，OOM 和 kill 为 0。以上为主 cgroup 消失前最后完整读数，与独立观察器一致，缺最终值。Android 退出 0，验收退出 1，未到桌面 | 工具副本峰值 5 个任务、6537216 字节，无任务或内存限额及 OOM。独立核实容器、卷、BinderFS、cgroup 和管道回收。累计完整冷启动 56 次、集成 46 次、分阶段 37 轮 |
| 17:14–17:19 · 四轮退出链复核 | I10w 三轮和 I10x 在 servicemanager 中止前分别尝试按需启动 stats 17、17、6、6 次，init 明确拒绝 16、16、5、5 次。r2 的 tryStartService 为每次请求新建线程，锁定 statsd.rc 只声明 class main，未声明 interface aidl stats | 四轮均见 servicemanager 收到 SIGABRT，后两轮此前还见 logd 中止。init 随后终止双 Zygote 和原 Keystore，重启的 Keystore 连续五次中止，触发关键服务保护。未取得原生退出栈，不能仅依时序归因 | 只读复核，零新增启动。下一轮在离线副本对照省去无效 stats 按需启动请求，保留权限及已发布服务路径 |
| 17:19–17:25 · I10y 主机对照与封装 | 原 NAS 应用查询夹具允许缺失的 stats 触发启动，新用例先失败。只在启用 boot_apps 且容器策略生效时对精确名称 stats 省去无效启动。44 项公开定向测试通过。独立 ASan、UBSan 差分 6576 组中仅 7 组目标启动由 1 次变为 0 次，另 6569 组无差异 | 校验 r2 statsd.rc、原源码、实际编译的八份输入和构建配方。编译副本只改查询处，管理器 SHA-256 `9a26fd0c716df3e30a3e0163f217dba2844808fa3f271ebca20275f7e15418c5`。导出与依赖一致。在 I10x 基础上只替换该程序，核验回读和属性，候选 `de39ee9440694e2d901c590be0b482f0c909029982d3bfa0d3dcf5f8c478d389` | 构建单元已退出，未启动的暂存容器已删除。冷启动零新增，累计 56 次、集成 46 次、分阶段 37 轮。待以相同配额冷启动 |
| 17:27–17:30 · I10y 冷启动 | 原配额和独立空白数据执行 `bash run-i10l-observed.sh "$image" --check`。原双 Zygote 501、615，SystemServer 657，SystemUI 1182，Launcher3 1377。原系统进程在 241 个任务通过早期网络检查。stats 按需启动和对应 init 报错均为 0，未见 servicemanager 中止。原 SystemServer 到达阶段 1000。164 字节派生通知的 policy、worksource、固定头、用户、32 字节声明与实际形态均匹配，原策略 allow=1，用户 0 进入 RUNNING_UNLOCKED | 进入前台等待时超时，退出 1，无复拍及末次网络检查。主实例实际峰值 508 个任务，配置仍为 504，任务上限事件 3 次，内存峰值 1056964608 字节、限额 1062 次，OOM 和 kill 为 0。工具副本峰值 6 个任务、13004800 字节，无任务或内存上限及 OOM。未见 system_app_crash 文件 | 独立复核两容器、临时卷、BinderFS、cgroup 和管道均已回收。累计完整冷启动 57 次、集成 47 次、分阶段 37 轮。本轮解锁成功无法解释 I10v 的拒绝 |
| 17:31–17:33 · I10y 退出栈及 ART 复核 | 原系统进程发出 LOCKED_BOOT_COMPLETED 后启动 android.ext.services 和 DeviceLockController。前者先报 pthread_create 失败，用户状态转换后原主 Zygote 615 在 Jit::PostZygoteFork 通过 AbstractThreadPool::CreateThreads 新建线程失败，收到 SIGABRT | 末次 498 线程快照含原 SystemServer 184、SystemUI 59、Launcher3 33、Settings 27、PermissionController 24 个线程。后续替换进程在初始化 ConnectivityService 时重复登记，不视为原进程首因。r2 AndroidRuntime 固定启用配置保存，关闭 JIT 编译仍可能启动线程池 | 只读复核，冷启动零新增。下一步降低重复线程池开销，保留真实开机路径、服务及配额 |
| 17:34–17:38 · I10z 软件图形对照准备 | r2 广播队列对有序及清单广播可立即调度，常规延迟不能保证错开首次解锁。改测图形线程开销。锁定 HWUI 的 Properties.cpp 支持调试选择 skiavk。基于 I10y 只增加 `debug.hwui.renderer=skiavk` 及回读，沿用原 SwiftShader 软件驱动，保留 ANGLE 和其他服务 | 候选 `44c8a7387fefd4efb33d2b08a9ec0e4d76ae8bea163d7b5c804c522a9dd332aa`。核对启动脚本摘要、差异、回读及镜像配置。未改默认图形路径 | 暂存容器回收，冷启动零新增。待核实实际图形线程、用户解锁和桌面 |
| 17:39–17:44 · I10z 冷启动 | 以独立空白数据和原配额执行 `bash run-i10l-observed.sh "$image" --check`。原双 Zygote 530、686，SystemServer 730，SystemUI 1229，Launcher3 1402 有启动记录。218 个任务时通过早期网络检查 | HWUI 报软件设备不支持所需的两个队列，显式指定 Vulkan 时不能回退。Settings 等进程因初始化失败反复中止。等待 sys.boot_completed 超时，验收退出 1，只见空通知。主实例峰值 488 个任务、0 次上限事件，内存峰值 1056964608 字节、限额 504 次，OOM 和 kill 为 0。未到同一开机位置，不据此推断性能改善 | 工具副本峰值 6 个任务、12320768 字节，无任务或内存限额及 OOM。两容器、临时卷、BinderFS、cgroup 和管道独立确认回收。累计完整冷启动 58 次、集成 48 次、分阶段 37 轮。撤下此对照，回到 I10y 图形配置 |
| 17:39–17:43 · I11a 主机准备 | 从既有的 64 位 Android 运行库缓存定位 r2 源码、对象、响应文件和原有 Zygote、Debug 适配对象。核实 ART 在 JIT 编译或配置保存启用时创建 JIT；正常分支固定加入 -Xjitsaveprofilinginfo | 旧输入在无配置保存选项的测试中失败。独立源文件仅当原始镜像模式、离线空白用户、指定产品与显式开关均匹配时对主 Zygote 关闭 JIT 编译和配置保存。主机检查通过，未改默认镜像 | 无新增 Android 启动。待增量构建和运行态检查 |
| 17:43–17:45 · 主机回归与 I11a 初次编译 | 新版已通过 `build/venv/bin/python tools/check.py --lint`，指定同版网络源码后 299 项 Python 测试中通过 296 项，3 项缺私有应用库跳过。Debug 和 sanitizers 各 2 项 CTest 通过。独立 64 位参数向量对照 5212 组，19 组命中，5193 组与 r2 相同，另拒绝 13 种变化输入 | 首次增量编译核对暂存 AndroidRuntime.cpp 摘要后，因旧模块裁剪缓存缺少生成的 android_os.h 失败。未进入链接、封装或 Android 运行。32 位运行库保持原样，不能复用此变换 | 构建单元已退出。完整冷启动累计 58 次、集成 48 次、分阶段 37 轮。定位原始生成头及依赖 |
| 17:46–17:50 · I11a 编译输入对照 | 复核裁剪缓存，缺失的 android_os.h 来自生成的标志库。仅对本次私有源码副本移除未直接使用的 include，保留原行号并重编未启用任何新逻辑的对照。组件已定义 74 项和未定义 260 项符号分别同原对象一致 | 对照库 SHA-256 `8961857b186e9139a4f686e446849cadeda35b5326e36e2e09f09d212d3d12db`，与原 J36a 库的整文件对比失败，未进入候选编译。29 个命名节中仅 .note.gnu.build-id 的 16 个字节变化 | 构建单元已退出，冷启动零新增。分别用原始缓存对象重链核验原库摘要，并对附加的缺头对照核实所有字节差异范围 |
| 17:50–17:51 · I11a 参照重链、增量编译及封装 | 使用未改动的原始对象与 J36a 同一组 Zygote 和 Debug 缓存对象，重链得到与原库逐字节相同的 `fc7281e140db670c5f1c5cdff60140cb280ae7abf105edcf5aa361179254071e`。另核对缺头对照的整文件，除 GNU build ID 的 16 个字节外全部一致，该对照整库摘要仍不同。移除未使用 include 的候选实际编译输入 `358d7e12f4ddb7d1f74349dda3c5fc75457e19a85c7eb950e3e7dfe25f47d4a7` | 受限增量构建的 64 位库 `2ce07e0ef86b62ea77c60a0eaa060a659cb865a8c6b06ff35aa6849780409f6b` 有 1850 个导出，依赖和 SONAME 一致。保留原 32 位库。从 I10y 仅替换 64 位库和带显式开关及回读的启动脚本，核对安装内容、权限及镜像配置。候选 `59b44a52b974cff63a8a329974f71d1cdb0d3c33b1f2531cda16b7054c6d3c7e` | 构建单元退出，暂存容器已回收。冷启动零新增，累计 58 次、集成 48 次、分阶段 37 轮。对照只用于独立副本，未修改默认配置 |
| 17:52–17:53 · I11a 冷启动 | 候选 `59b44a52b974`，原配额、独立空白数据，执行 `bash run-i10l-observed.sh "$image" --check`。原双 Zygote 506、616，SystemServer 655，SystemUI 1160，Launcher3 1296。249 个任务时通过早期网络检查。派生通知 32 字节形态匹配，allow=1。完成开机和动画退出，执行一次上滑，通过 home 属性等待，随后 live.sh 返回失败 | 峰值快照只余 1 个 JIT 工作线程，原系统进程 190 个线程。主实例峰值 504 个任务、17 次限额，内存峰值 1035972608 字节，内存限额、OOM 和 kill 均为 0。ManagedProvisioning 创建线程失败，原系统进程随后在 NasDropBox.startCrashReport 创建线程时抛出致命错误。此时已过早期开机条件，不能扩大排队规则来掩盖任务耗尽。退出 1，无 system_app_crash 文件、截图或末次网络检查 | 工具副本峰值 6 个任务、12574720 字节，无任务或内存限额及 OOM。容器、临时卷、BinderFS、cgroup 和管道独立核实回收。累计完整冷启动 59 次、集成 49 次、分阶段 37 轮。待复验同镜像下的峰值时序 |
| 17:58–18:02 · I11b 运行准备 | 复用同一镜像时未创建独立的运行目录，原预检要求目录存在，首次、复查、跟踪及调整后的两次检查均在写入前被拒 | 五次均未启动构建或 Android，未创建容器或卷，累计 59 次、集成 49 次、分阶段 37 轮 | 改为先核实上一轮回收、候选和目录不存在，再创建本次独立目录 |
| 18:03–18:05 · I11b 同镜像复验 | 同一 I11a 镜像、独立空白数据及原配额，执行 `bash run-i10l-observed.sh "$image" --check`。原双 Zygote 503、592，SystemServer 629，SystemUI 1123，Launcher3 1259。235 个任务时通过早期网络检查，派生通知 32 字节形态匹配，allow=1，原系统进程确认用户 0 进入 RUNNING_UNLOCKED。上滑一次后前台等待超时 | 末次原进程快照仅 1 个 JIT 工作线程。acore、LatinIME 创建线程失败，原系统进程又在开机后的 NasDropBox.startCrashReport 抛出致命错误。退出 1。只核对 DropBox 两份文件的元数据，大小 1927 和 2771 字节。主实例峰值 507 个任务、9 次限额，内存峰值 1056964608 字节、限额 122 次，OOM 和 kill 为 0 | 工具副本峰值 6 个任务、9015296 字节，无任务或内存限额及 OOM。两容器、卷、BinderFS、cgroup 和管道独立确认回收。累计完整冷启动 60 次、集成 50 次、分阶段 37 轮 |
| 18:05–18:06 · I11b 绑定复核 | 比对原 SystemServer 的启动记录、同 PID 审计及异常栈。DocumentsUI 1510 的 activity 查询成功但 overlay 被拒，ThemeOverlayManager 第 74 行调用空接口。Contacts 1612 启动 SdnProvider 时两次 activity 查询被拒，ActivityThread.attach 空引用。2362 为另一进程 LatinIME | 同版 DocumentsUI 及 Framework 服务注册代码确认 overlay 查找路径，Contacts 清单与独立包名一致。应用身份按原进程 PID 核对，避免把相邻的另一个崩溃归给联系人进程 | 只读核对，零新增。下一步精确验证单包、目录、已发布句柄、拒绝路径与线程峰值 |
| 18:07–18:09 · I11c 主机回归 | 按 I11b 的同 PID 拒绝与同版调用点，补充 DocumentsUI 查询已发布的 overlay、单包 Contacts 查询已发布的 activity。修正前合成和真实名单共 3 项失败，修正后 3 项通过，绑定与离线定向共 44 项通过 | 保留独立包集合、目录属主和模式、已发布句柄、调用 PID 和审计检查。仅诊断副本，未开启额外服务。NAS 启动零新增，累计完整 60 次、集成 50 次、分阶段 37 轮 | [回归](../../aosp/test_nas_boot_bind.py) 使用私有空白样本，未读用户数据。待在同镜像基线上验证真实查询与后续绑定 |
| 18:11–18:12 · I11c 增量编译 | 核对隔离目录、配额、磁盘、上一轮回收、锁定的原始 Access.cpp 与 ServiceManager.cpp、I10y 管理器及 8 份输入。还原并重新生成访问函数，确认只改变一处查询入口和 app_queries.h。沿用原编译命令，核对实际输入、ELF 标记、导出符号、动态依赖 | 仅替换 I11a、I11b 镜像内的 servicemanager，摘要 `9326cc65a2a5c5f54dd89918b9128c92756934c24d79ce38e14836b3c8ae94bc`。文件回读、权限、镜像文件差异和配置核对通过。候选 `0ca1c0f77c5e42bef931ee29a119f6a8bbc6380a17028fa9339841855ae11aff` | 暂存容器已删除，编译单元退出。启动零新增，累计完整 60 次、集成 50 次、分阶段 37 轮。下一步按 I11b 相同条件检查两处查询与应用生命周期 |
| 18:12–18:14 · I11c 冷启动 | 沿用 I11b 配额、独立空白数据和 `bash run-i10l-observed.sh "$image" --check`，仅换管理器。原双 Zygote 502、590，SystemServer 629，SystemUI 1116，Launcher3 1262。在 227 个任务时通过早期网络检查，阶段 1000 返回，派生通知 32 字节形态匹配、allow=1，用户 0 进入 RUNNING_UNLOCKED。DocumentsUI 1480 的 activity 与 overlay 均走同一单包身份并获准，未见原 ThemeOverlayManager 空引用。联系人应用本轮未取得独立进程样本 | 开机后 ExternalStorage、原 Launcher3 和 ContactsProvider 的 acore 先后遇到线程创建失败。原 SystemServer 629 在 NasDropBox.startCrashReport 创建线程失败并退出，未见报告文件。前台等待超时、退出 1。主实例任务峰值 504、6 次限额事件，内存峰值 899047424 字节，内存限额、OOM 和 kill 均为 0。原 SystemServer 峰值采样 189 个线程 | 工具副本峰值 6 个任务、7217152 字节，无限额及 OOM。两容器、卷、BinderFS、cgroup 和管道独立复核已回收。累计完整 61 次、集成 51 次、分阶段 37 轮。尚无桌面复拍、末次网络存活或联系人绑定运行证据 |
| 18:07–18:14 · I11c 独立主机对照 | 锁定前后源码，用 Clang ASan 与 UBSan 检查每版 78,560 组路径，两处目标共 55 组产生预期变化，78,505 组不变；另核对每版 30 组关闭 boot_apps 的路径及 15 组既有 C++ 回归主体 | 联系人 activity 与 DocumentsUI overlay 的变化独立核对。权限查询、订阅、元数据、未发布句柄、错误名单或目录、隔离开关及审计写失败行为通过 | 仅主机，冷启动零新增。试验矩阵并不覆盖 Android 跨进程启动时序 |
| 18:15–18:18 · I11d 广播对照准备 | I11c 峰值前，锁定与解锁广播、服务绑定及内容提供者启动相互叠加。复核 r2 BroadcastConstants 与 BroadcastQueueImpl，冷进程广播本来串行等待 attach，运行队列和额外紧急队列会决定 attach 后的接收者重叠。I10j 在旧镜像上单队列仍达限额 | 基于 I11c 仅替换启动脚本，在双 Zygote 前读取普通 1、额外紧急 0。Bash 两版语法、原脚本摘要、差分、回读、配置与已授权环境通过。候选 `d89d3ed7db29a6e9f598a937eeb33f833a90b71464b500a655ff98fad54c6c2d` | 私有暂存容器已删除，未启动 Android。累计完整 61 次、集成 51 次、分阶段 37 轮。保留真实广播接收、原资源限额与验收入口 |
| 18:18–18:21 · I11d 单广播队列冷启动 | 普通队列 1、额外紧急 0。原双 Zygote 508、607，SystemServer 652，SystemUI 1168，Launcher3 1302。232 个任务时原系统进程通过早期网络检查，阶段 1000 返回，派生通知 32 字节形态匹配、allow=1，用户 0 解锁。DocumentsUI 1598 的 activity 获准，该轮未取得 overlay 或单包联系人查询 | 主实例峰值 504、7 次任务限额，内存峰值 1056964608 字节、443 次内存限额，OOM 与 kill 为 0。原系统进程峰值采样 192 个线程。原 Launcher3 与 SystemUI 创建线程失败，acore 在初始化 PeopleProvider 时收到 EAGAIN，原 SystemServer 在报告路径收到相同错误后退出。前台等待超时，退出 1，无报告文件 | 工具副本峰值 6 个任务、9699328 字节，两项限额及 OOM 均为 0。两容器、卷、BinderFS、cgroup 和管道独立复核已回收。累计完整 62 次、集成 52 次、分阶段 37 轮。未保留单队列配置 |
| 18:15–18:18 · I11c 完整主机检查 | 首次直接执行仅可读脚本被系统拒绝，改用 Bash 运行同一检查。指定已核实的 r2 网络管理源码，`tools/check.py --lint` 成功，Python 299 项中 296 通过，两个应用库缺少输入导致三项跳过 | Debug 和 ASan、UBSan 各通过两项 CTest | 主机检查不新增 Android 启动，联系人、持久桌面与末次服务存活仍未验收 |
| 17:59–18:01 · I11e 增量编译 | 核对隔离目录、配额、磁盘、上一轮回收、锁定的原始 ProcessState.cpp、原构建图和响应文件、已安装 libbinder 及生成头摘要。在原路径分别编译未改源码的对照和仅将 `DEFAULT_MAX_BINDER_THREADS` 从 15 改为 2 的候选，沿用原 LTO 与链接参数，剥离后核对 1189 个导出符号及 10 项依赖和 SONAME。另用 `llvm-dis` 对比两份 bitcode，忽略模块标识和 DIFile 校验行后 15 处差异均为 15 改为 2 | 对照摘要 `5ef6d788acb6cd4cf9478e4cfe027ee64bf238d6907ce5d111428aac149d8db0`，候选摘要 `beb5ed1a5e0fbe51f042ac99c2a8777d0249824c8000eb07fc13f56ae661b65a`。仅改默认 Binder 线程池上限，32 位库未改 | 构建单元退出，未启动 Android。累计完整 62 次、集成 52 次、分阶段 37 轮 |
| 18:01 · I11e 封装 | 以 I11c 镜像为基线，在限额 32 任务、1 GiB 内存、1 CPU、无网络的私有暂存容器中仅替换 `/system/lib64/libbinder.so`，回读摘要与属主，核对镜像差异仅此一项及层继承 | 候选 `sha256:46853bf84c1fcf3318046734f2f87ec6e116da4c4cb7a4d400a5ed83d1c03bf5`，暂存容器已删除 | 未启动 Android。累计完整 62 次、集成 52 次、分阶段 37 轮。待按原配额冷启动核对任务峰值与开机后的报告路径 |
| 18:02–18:04 · I11e 冷启动 | 候选 `46853bf8…`，沿用原配额、独立空白数据和 `bash run-i10l-observed.sh "$image" --check`。原 zygote64 579（启动时钟 95440421）、SystemServer 617、SystemUI 1098 和 Launcher3 1265 均有启动记录。226 个任务时通过早期网络检查，用户 0 解锁 | 原 SystemServer 在 10:03:33.952 的 finishBooting 写入 `sys.boot_completed` 和 `dev.bootcomplete`。10:03:34.950–34.958，联系人 1522、DocumentsUI 1504 和原 SystemServer 617 先后创建线程失败，DocumentsUI 抛出致命错误，原系统进程在 `NasDropBox.startCrashReport` 重新抛出原 OOM，排队规则因早期条件不再成立而未入队，原进程退出。前台等待超时、退出 1，无桌面复拍与报告文件。主实例峰值 504、4 次任务限额事件，内存峰值 1056964608 字节、限额 383 次，OOM 和 kill 为 0。峰值快照含原 SystemServer 190 线程（Binder 17）、SystemUI 52、Launcher3 37、SurfaceFlinger 24、PermissionController 21、acore 18、NetworkStack 14、audioserver 12、电话 12、DocumentsUI 11 个线程；默认 Binder 池降为 3 个线程，全实例 Binder 线程 89 个 | 工具副本峰值 5 个任务、5730304 字节，无任务或内存限额及 OOM。两容器、卷、BinderFS、cgroup 和管道独立确认已回收。累计完整冷启动 63 次、集成 53 次、分阶段 37 轮。保留真实开机路径、原配额与零限额事件要求 |
| 19:14–19:19 · I11f 增量编译 | 核对隔离目录、配额、磁盘、上一轮回收、锁定的原始 ProcessState.cpp、原构建图和响应文件、已安装 libbinder 及生成头摘要。在原路径分别编译未改源码的对照、仅将 `DEFAULT_MAX_BINDER_THREADS` 改为 1 的中间版和叠加 `setThreadPoolMaxThreadCount` 上限 8 的候选，沿用原 LTO 与链接参数，剥离后核对 1189 个导出符号及 10 项依赖和 SONAME。用 `llvm-dis` 按函数归一化对比 bitcode：中间版仅 4 个函数共 44 行变化；候选相对中间版仅 `setThreadPoolMaxThreadCount` 增加 `umin.i64 %1, 8`，123 行变化 | 对照摘要 `9eb8a5f56c4c8c94cf88dc0669d84ce0986c8a94eba0f7c0e4b0406af4d4929b`，候选摘要 `5a4f91f538de30578b01536b3493affb7d156cae98d7ccbc963248190245ef92`。32 位库未改 | 构建单元退出，未启动 Android。累计完整 63 次、集成 53 次、分阶段 37 轮 |
| 19:19–19:21 · I11f 封装 | 以 I11e 镜像为基线，在限额 32 任务、1 GiB 内存、1 CPU、无网络的私有暂存容器中仅替换 `/system/lib64/libbinder.so`，回读摘要与属主，核对镜像差异仅此一项及层继承 | 候选 `sha256:a97a200c06602f480b5135935dd3b090424d08c5f4db8273f4240a0e7e679f4a`，暂存容器已删除 | 未启动 Android。累计完整 63 次、集成 53 次、分阶段 37 轮。待按原配额冷启动核对任务峰值 |
| 19:21–19:26 · I11f 冷启动 | 候选 `a97a200c…`，沿用原配额、独立空白数据和 `bash run-i10l-observed.sh "$image" --check`。原 zygote64 571、SystemServer 600、SystemUI 1076 和 Launcher3 1222 均有启动记录。241 个任务时通过早期网络检查，用户 0 解锁。阶段 1000 于 11:25:45.621 返回；`FinishBooting` 于 11:25:45.811 完成，11:25:57.728 发出用户 0 的 BOOT_COMPLETED | 原 SystemServer 在 11:25:57.787–57.792 于 `BootReceiver.onReceive` 主线程创建线程失败，同时快捷搜索 2389 与锁屏控制器 2390 在 `Daemons.startPostZygoteFork` 创建线程失败，原系统进程抛出 `FATAL EXCEPTION IN SYSTEM PROCESS: main`，两新进程随后报栈损坏。开机完成后 Settings 的四个进程启动即被当作空进程回收；artd 765、767 在 dexopt 时 Binder 池饥饿 8158 毫秒，媒体存储 1489、配置服务 1521 与媒体模块 1559 出现空引用。启动脚本打印过 `cm17-desktop ready` 并执行一次上滑，随后 `evidence.py starts` 因 zygote 被重新拉起而失败（第 366 行），退出 1，无桌面复拍。Dropbox 目录保留 2,202 和 1,018 字节的两份 `system_app_crash` 文件，未读正文。主实例峰值 504、3 次任务限额事件，内存峰值 1056964608 字节、限额 789 次，OOM 和 kill 为 0。峰值快照含原 SystemServer 183 线程（Binder 9）、SystemUI 50、Launcher3 35、SurfaceFlinger 24、PermissionController 20、acore 18、NetworkStack 13、audioserver 11、电话 11、扩展服务 10、keystore2 8、SE 8 个线程；全实例 Binder 线程 70 个，较 I11e 的 89 个减少 19 个 | 工具副本峰值 5 个任务、9256960 字节，无任务或内存限额及 OOM。两容器、卷、BinderFS、cgroup 和管道独立确认已回收。累计完整冷启动 64 次、集成 54 次、分阶段 37 轮。保留真实开机路径、原配额与零限额事件要求 |
| 19:26–19:31 · I11f 主机检查 | 指定本机 JDK 17、项目同版 LLVM 的 clang++、clang-format、clang-tidy 及已核实的 r2 网络管理源码，运行 `tools/check.py --lint` 和 sanitizers 预设。首次使用系统 clang++ 时因 CommandLineTools 缺少 libc++ 头文件失败，改用 Homebrew LLVM 工具链后通过 | Python 299 项中 296 项通过，3 项缺私有应用库跳过。Debug 和 sanitizers 各通过 2 项 CTest | 主机检查不新增 Android 启动，桌面复拍与报告内容仍未验收 |

## 2026-12-20 · M1-03 服务就绪与离线桌面验收

沿用 NAS 的隔离副本、独立空白数据、断网和合计 2 核、1 GiB、512 个任务（主实例 504、工具副本 8）的配额。时间均为北京时间。各轮均用 `bash run-i10l-observed.sh "$image" --check` 启动；镜像、构建和输入摘要留在私有工作区。

| 时间与任务 | 方法 | 结果与开机位置 | 次数、恢复与下一步 |
|---|---|---|---|
| 17:44–17:47 · I11g 增量构建与封装 | 在 I11f 上重编 `ProcessState.o`，把 `setThreadPoolMaxThreadCount` 的显式上限从 8 改为 6；启动脚本把 `kotlinx.coroutines.scheduler.core.pool.size` 从 2 改为 1，并在 `sys.boot_completed` 之后停用 `com.android.devicelockcontroller` 和 `com.android.photopicker`。核对 1,189 个导出、10 项依赖和 SONAME，封装只改 `/system/lib64/libbinder.so` 与 `/system/etc/cm17/boot.sh` | 库 `0ee2ffa69b0b9664…`，候选 `e352f12e…`；镜像差异仅此两项及父目录 | 未启动 Android，计数不变。暂存容器已回收 |
| 17:47–17:50 · I11g 冷启动 | 候选 `e352f12e…`，原配额、独立空白数据。216 个任务时通过早期网络检查；两条停用命令回读 `disabled-user`，但 `DeviceLockService` 在用户解锁时又把设备锁控制器置回启用。原 SystemServer 开机后仍创建线程失败（`pthread_create` 4 次记录）并反复重启（12 次系统进程致命异常），前台未到达 | 主实例峰值 504、4 次任务上限事件，内存峰值 1056964608、216 次内存限额，OOM/kill 0。退出 1 | 完整 65 次、集成 55 次、分阶段 37 轮。启动器清理 `containers=none volumes=none`。下一步继续压峰 |
| 17:51–17:53 · I11h 启动脚本对照 | 把停用对象改为 9 个 `PRE_BOOT_COMPLETED` 组件（文档、配置、日历、联系人、媒体和 4 个设置接收者），提前到 `sys.boot_completed` 之前；只换 boot.sh。编辑时误删 `wait_for 90 prop sys.boot_completed 1`，本轮不能当作组件停用的有效对照 | 组件停用命令回读 `disabled-user`，但 9 个 pre-boot 接收者仍逐条触发；原 SystemServer 仍创建线程失败（5 次任务限额事件、12 次系统致命异常）；退出 1 | 峰值 504、内存 1053794304、内存限额 0、OOM 0。完整 66 次、集成 56 次、分阶段 37 轮。候选 `c0465f61…` 与失败一起保留 |
| 17:56–17:57 · I11i 启动脚本对照 | 改为包级停用：`com.android.documentsui`、`managedprovisioning`、`providers.calendar`、`providers.contacts`、`providers.media.module`、`settings`、`photopicker`。在 `sys.boot_completed` 前停用，`sys.boot_completed` 后等待 15 秒再启用并回读；只换 boot.sh。候选 `2a4a7456…` | `Pre-boot of` 降为 0 条，迁移路径跳过 | 未启动 Android。暂存已回收 |
| 17:57–17:59 · I11i 冷启动 | 候选 `2a4a7456…`，原配额、空白数据。解锁后 `PowerManagerService` 线程在 ANGLE/Vulkan `thread constructor failed` 处 SIGABRT，`logd` 收到一次 SIGABRT；前台未完成，退出 1 | 主实例峰值 504（`pids.peak` 510）、4 次任务上限事件，内存峰值 1038606336、0 次内存限额，OOM 0 | 完整 67 次、集成 57 次、分阶段 37 轮。下一步：LatinIME 解锁后仍启动并常驻 15 线程 |
| 18:00–18:01 · I11j 启动脚本 | 在 I11i 的停用列表加 `com.android.inputmethod.latin`，且不在前台流程前启用；其余 7 个仍在 15 秒后启用。只换 boot.sh。候选 `1521d2b7…` | 未启动 Android | 暂存已回收 |
| 18:00–18:04 · I11j 冷启动 | 候选 `1521d2b7…`，原配额、空白数据。`--check` 通过：63 秒到桌面（492 个任务），215/216 秒复拍（429 个任务），首末网络管理存活，两次 720×1280 截图；清理 `status=0`。`boot.log` 仍记录 14 次应用致命异常：11 次 `attachApplication` 空引用（多个 boot receiver 的 `activity` 查询被拒）、2 次 devicelock 的 `device_lock`、1 次 media `MtpDocumentsProvider` 的 `uri_grants`；Dropbox 有 3 份 `system_app_crash` 元数据（2,556、2,203、2,545 字节），未读正文 | 主实例峰值 504、任务上限事件 0；内存峰值 1053638656、0 次内存限额；OOM/kill 0。工具副本峰值 6、无事件。退出 0 | 完整 68 次、集成 58 次、分阶段 37 轮。下一步：为已发布服务查询补允许规则 |
| 18:07–18:08 · I11k 服务管理器增量构建与封装 | 扩充 `app_queries.h`：增加 10 个已见单包（camera2、cellbroadcastreceiver.module、devicediagnostics、federatedcompute.services、healthconnect.controller、imsserviceentitlement、messaging、ondevicepersonalization.services、packageinstaller、rkpdapp），UID 1027（nfc）和 2000（shell）设单包绑定，`uri_grants`、`device_lock`、`device_policy` 加入 BootBinding；重编 servicemanager，2 个导出与 10 项依赖同旧版。由 I11j 镜像只换 `/system/bin/servicemanager` | 管理器 `0018ee9b…`，候选 `04b9d659…`。检查发现 `AuditBootQuery` 的 `bindingQuery` 仍只列 4 个旧服务，留待下一轮 | 未启动 Android，暂存已回收 |
| 18:09–18:11 · I11k 冷启动 | 候选 `04b9d659…`，原配额、空白数据。新单包能 attach，已发布查询的旧门槛仍未覆盖 `device_lock` 等；`logd` 收到 2 次 SIGABRT 后重启，前台未完成，退出 1 | 主实例峰值 505、5 次任务上限事件；内存峰值 967102464、0 次内存限额；OOM 0；应用 FATAL 0 | 完整 69 次、集成 59 次、分阶段 37 轮。下一轮同时修 `bindingQuery` 并把显式 Binder 上限降至 4 |
| 18:11–18:13 · I11l 增量构建与封装 | 在 I11k 基础上把 `setThreadPoolMaxThreadCount` 的显式上限从 6 改为 4，重编候选 `5682279c…`；以 I11k 镜像为基线只换 `/system/lib64/libbinder.so` | 候选 `2f5b0791…` | 未启动 Android，暂存已回收 |
| 18:13–18:15 · I11l 冷启动 | 候选 `2f5b0791…`。仍有 5 次应用致命异常：devicelock 的 `device_lock`、media 的 `uri_grants` 等，确认 `bindingQuery` 未含新服务；`logd` 未复现 SIGABRT，但前台未完成，退出 1 | 主实例峰值 503、任务上限事件 0；内存峰值 967835648、0 次内存限额；OOM 0 | 完整 70 次、集成 60 次、分阶段 37 轮。下一轮把三个服务加入 `bindingQuery` 重建管理器 |
| 18:15–18:16 · I11m 服务管理器再构建与封装 | 在 I11k 的构建上把 `device_lock`、`device_policy`、`uri_grants` 加入 `AuditBootQuery` 的 `bindingQuery` 条件，重编 servicemanager（`6a696f38…`）；以 I11l 镜像为基线只换 `/system/bin/servicemanager` | 候选 `37e7a0f6…` | 未启动 Android，暂存已回收 |
| 18:16–18:20 · I11m 冷启动 | 候选 `37e7a0f6…`。`--check` 通过：57 秒到桌面，209/210 秒复拍；首末网络管理存活，两次 720×1280 截图；退出 0。`boot.log` 余 2 次 FATAL：legacy `com.android.cellbroadcastreceiver` 的 `activity` 被拒（未在单包名单），`com.android.nfc` 走 `caller` 查询路径；Dropbox 无报告文件（`dropbox-tmpfs-readable`） | 主实例峰值 501、任务上限事件 0；内存峰值 984465408、0 次内存限额；OOM 0。工具副本峰值 6、无事件 | 完整 71 次、集成 61 次、分阶段 37 轮。下一轮停用两个遗留包 |
| 18:23–18:24 · I11n 启动脚本 | 在 I11m 的启动脚本停用 `com.android.cellbroadcastreceiver` 和 `com.android.nfc`，前台流程前不启用；只换 boot.sh。候选 `de916eec…` | 未启动 Android | 暂存已回收 |
| 18:24–18:27 · I11n 冷启动 | 候选 `de916eec…`。应用 FATAL 0；`logd` 再收到 1 次 SIGABRT，前台未完成，退出 1 | 主实例峰值 504、2 次任务上限事件；内存峰值 894943232、0 次内存限额；OOM 0 | 完整 72 次、集成 62 次、分阶段 37 轮。继续停用两个 boot 期进程 |
| 18:29–18:30 · I11o 启动脚本 | 在 I11n 的启动脚本再停用 `android.ext.services` 与 `com.android.keychain`（前台流程前不启用）；只换 boot.sh。候选 `3407c3a4…` | 未启动 Android | 暂存已回收 |
| 18:30–18:34 · I11o 冷启动 | 候选 `3407c3a4…`，原配额、独立空白数据。`--check` 通过：63 秒到桌面（488 个任务），215/216 秒复拍（422 个任务）；两次截图 `fa2231f1…` 与 `bb3572a8…`；首末网络管理存活；`activity`、`network_management`、`netstats`、`connectivity` 归原 SystemServer 566，netd 与 dnsresolver 同属 368，`CM17Net listeners=4`；用户 0 解锁，Keystore 派生通知 allow=1；`boot.log` 的 Java `FATAL EXCEPTION` 为 0，另有 1 次 `com.android.shell` 的 native `JNI FatalError`（`capset` EPERM）SIGABRT 与随后 start timeout；清理 `status=0` | 主实例峰值 498、任务上限事件 0；内存峰值 969576448、0 次内存限额；OOM/kill 0。工具副本峰值 5、无事件 | 完整 73 次、集成 63 次、分阶段 37 轮。独立只读核对：无 `cm17-desk-*` 容器与卷，无 i11o 单元、FIFO；残留的 docker scope 属既有团队容器。通过 |
| 19:29–19:34 · I11o 主机检查 | 指定本机 JDK 17、项目同版 LLVM 与已核实的 r2 `NetworkManagementService.java`，运行 `build/venv/bin/python tools/check.py --lint` 和 sanitizers 预设 | Debug 与 sanitizers 各 2 项 CTest 通过。Python 299 项中 296 通过、3 项缺私有应用库跳过（含 11 项 r2 源码 JVM 差分），clang-format 与 clang-tidy 通过 | 主机检查不新增 Android 启动。不覆盖应用功能结果、完整应用集与 M1-10 控制台 |
| 19:30–19:36 · I11o 原始证据回读 | 从 NAS 取回 I11o 运行目录到 `build/service17/i11o/pass-work/`，核对 `owners`（activity、network_management、netstats、connectivity 均为 566）、`dns-early`/`dns-late`（netd 与 dnsresolver 均为 368）、`cm17-network-first/last.owners`（SystemServer 566、netd 368、dnsresolver 368、启动时钟 104249618 一致）、两张截图摘要 `fa2231f1…`/`bb3572a8…`、`RUNNING_UNLOCKED`、`IKeystoreAuthorization … allow=1` 和 `CM17Net listeners=4` | `boot.log` 的 `FATAL EXCEPTION` 计数为 0。`owners` 一行 `dnsresolver=` 为空是查询时刻差异；`dns-early`/`dns-late` 均有值。独立只读核对无 `cm17-desk-*` 容器与卷、无 i11o 单元、无 FIFO | 只读复核，不新增启动 |
| 19:35–19:37 · 独立验收审查（只读） | 独立于实现者的审查者按 Issue #8 逐条核对提交 `ec81f9c` 与原始记录，指出：`offline_dns.py` 生成的 `bindingQuery` 仍未包含新加入的 `device_lock`、`device_policy`、`uri_grants`，按仓库重建管理器会再次拒绝；裁剪 12 包下 M1-03/06/07 的勾选与“通过”措辞应收窄；I11o 原始 workdir 当时未取回本地 | 认可核心整机结果（63 秒、215/216 秒、峰值 498、零限额、零 OOM、零 FATAL），要求先修源码一致性并收紧文档措辞、补原始证据 | 记录于本节；待修后复审 |
| 19:37–19:44 · 源码一致性修正与文档收紧 | 在 `offline_dns.py` 的 `bindingQuery` 条件补入 `device_lock`、`device_policy`、`uri_grants`，并给 `test_nas_boot_bind.py` 增加三服务的正例、未发布拒绝与未知包拒绝断言；文档改为“空白实例裁剪配置下通过”，把 12 包的组成写成 6 个承载 9 个 pre-boot 接收者的包加 `photopicker`（7 个恢复）和 5 个保持停用，修正 `I10v` 笔误。重跑 `test_nas_boot_bind` 15 项通过 | 源码重建管理器需在 NAS 上复验；本轮仅主机与文档。重新运行完整 `tools/check.py --lint`，结果见下一条 | 无 Android 启动，计数不变 |
| 19:44–19:50 · 独立审查 `ec81f9c`（只读） | 独立审查者核对提交与原始记录，结论“阻塞，需修改后复审”。阻断：`offline_dns.py` 的 `bindingQuery` 缺 `device_lock`、`device_policy`、`uri_grants`，按提交源码重建管理器不会复现 I11o 的放行。高：UID 1027/2000 路由不在 I11o 实际运行的二进制中。中：I11o 的 `com.android.shell` native `JNI FatalError`（capset EPERM）SIGABRT 被“FATAL 0”掩盖；M1 勾选缺“裁剪配置下”限定；desktop README 未写 12 包停用；`ro.cm17.no_jit_profile` 无说明；I11j 时序数字误写；包数表述有误 | 审查确认核心整机数字（63 秒、215/216 秒、498、零限额、零 OOM、两图、网络归属、allow=1），要求修源码一致性、收紧措辞、补原始证据 | 只读审查，无 Android 启动 |
| 19:50–19:55 · 审查修复 | `offline_dns.py` 的 `bindingQuery` 补三项服务；`test_nas_boot_bind.py` 新增三项服务正例、未发布与未知包拒绝断言；撤回 1027/2000 的 UID 门与对应测试，使仓库与 I11o 实际二进制一致（`app_queries.h` 中的条目保留并注明未经整机验证）。文档改为“空白实例裁剪配置下通过”，补 shell native 崩溃、I11j 实际时序（63 秒、215/216 秒、429 任务）、12 包构成，desktop README 补 12 包停用与私有构建说明。提交 `71b161a` | 修复后重跑 `test_nas_boot_bind` 15 项通过。对提交 `71b161a` 重跑 `tools/check.py --lint`：`host-check-i11o-final2.log` 299 项中 296 通过、3 项跳过，退出 0；sanitizers 结果未变（无 C++ 变更）。待复审 | 无 Android 启动，计数不变 |
| 19:56–20:05 · 审查复审 | 独立审查者复核 `71b161a`：阻断已解除，未发现新的代码阻断，认为可合并；同时指出 3 处非阻断措辞（总览“当前步骤”过期、blockers 首段 1027/2000 未加限定、“致命异常 0”只覆盖 Java）。随后按建议改了这 3 处，并提交文档改动 | 复审确认：仓库 `offline_dns.app_access` 输出与 I11m 构建脚本一致、`app_lookup` 输出与 I10y 基线一致；UID 门与 I11o 一致；`final2` 主机检查覆盖最终测试状态。未在 NAS 上实际重编管理器做字节比对 | 只读复审，无 Android 启动 |

## 2026-12-25 · Issue 8 提供者查询与报告复核

北京时间。沿用 I11o 的 NAS、空白 tmpfs、断网、只读根、12 包裁剪与原 2 核、1 GiB、512 任务总配额。原始记录保留在私有工作区。下列主机与源码对照均不新增 Android 启动。

| 时间与任务 | 操作和输入 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 22:07–22:17 · 接手前主机与预检 | 复核已有 JDK 17 合成报告回归与三个错误副本。首次 NAS 预检查找旧路径，改核对 I11m 的 compiled/manager-audio | JVM 9 项通过，丢弃、同步执行、重复执行均被拒。旧路径报 `No such file or directory`，实际产物为 `6a696f38…`。sanitizers 2 项通过，原 lint 日志中断，不能算通过 | 未启动，完整 73 次、集成 63 次、分阶段 37 轮 |
| 22:22–22:23 · I11p 前测 | 复核 I11o 审计和异常链。下载、电话与联系人提供者取不到 permission_checker，原联系人提供者共享组可查。用当前回归测试运行 `e7e122c` 旧代码 | 旧版 15 项中 1 项在 lookup 与预期不等处中止。仅允许完整系统包组与已发布句柄后 15 项通过，DropBox 9 项通过。核对上轮回收和输入摘要 | 未启动。共享 UID 的粒度为全组，未授权调用方代查 |
| 22:24–22:26 · I11p 构建与封装 | 同版源码生成查询门，Access.cpp `15179ff3…`、ServiceManager.cpp `d883229d…`、app_queries.h `342406c5…`，仅重编服务管理器 | 导出与动态依赖不变。I11o 镜像只换 servicemanager 为 `39cd16b4…`，回读内容、属主、模式、配置和新增层通过，候选 `5a47e092…` | 暂存已回收，未启动 |
| 22:26–22:28 · I11p 冷启动 | 私有 `bash run.sh` 调用 `run-i10l-observed.sh <镜像摘要> --check`。原 SystemServer 605 早期网络存活，网络栈 1117 完成第 4 个回调登记。四组 permission_checker 查询全部允许，相关空引用 0 | 启动动画正常退出，五个原始身份已记录。锁屏重现，窗口管理器活动超时 10 秒后休眠，未记录上滑，`exit=1 phase=foreground line=320`，未复拍。shell 的 capset 仍中止一次。主实例峰值 502、任务事件 0、内存 1056964608、内存 max 534、OOM/kill 0。辅助峰值 6、12517376，事件 0 | 退出 1。确认容器、卷、BinderFS、两个 cgroup、管道和运行单元已回收。完整 74 次、集成 64 次、分阶段 37 轮 |
| 22:26–22:29 · 报告与主机复核 | 从 I10v 原始失败轮按标签、线程、时间匹配 tmpfs 元数据，与 r2 AMS 和 DropBoxManagerService 对照。另核对 I11j 三个添加事件与三个文件 | I10v 原 SystemServer 618 的 1353 线程记录 EAGAIN 与排队，662 线程在 15:19:12.945 UTC 记录唯一一次添加，文件时间一致，5225 字节。该线程在 210 ms 后和后续多秒继续处理工作。详见[证据边界](../../aosp/container17/diagnostic/nas/README.md#报告后台执行的证据)。首次完整 lint 300 项中 297 通过、3 项跳过，Debug 与 sanitizers 各 2 项通过 | 未读取报告正文。历史失败仍计失败，不将 I11j 普通写入当作 EAGAIN 回退 |
| 22:28–22:33 · I11q 主机前测 | 依独立测试意见补低 UID、精确服务名、身份变化、目录、二次报告与告警分配失败反例，25 项通过。I11p 中 UID 1073 四次查询 netstats 被拒，OffloadController 与 BpfCoordinator 各出现 1 次注册空引用 | 新断言在 I11p 策略失败。将已发布 netstats 限于完整网络栈三包组，重新运行绑定与 DropBox 25 项通过。未开放网络或注册权限 | 未启动。保持前台健康检查和时限，下一轮复测网络栈与唤醒 |
| 22:35–22:36 · I11q 重编封装 | 仍以 I11o 为基线，仅换管理器。与 I11p 相比仅 app_queries.h 变为 `261d9087…`，管理器 `369140ff…` | 导出、依赖、装入回读与镜像差异检查通过，镜像 `aa2d268d…` | 暂存已回收，未启动 |
| 22:36–22:38 · I11q 冷启动 | 与 I11p 相同运行器。系统进程 580 通过阶段 1000，netd 376 收到网络栈 1077 第四个回调。netstats 拒绝和两项 offload 注册空引用归零，四组 permission_checker 通过，派生通知允许 | 前台再次在 320 行超时，未见上滑。窗口休眠超时 10 秒覆盖设置的 1800 秒。shell 仍中止一次。主峰值 494、任务事件 0、内存 1056964608、max 127、OOM/kill 0；辅助 5、5185536，事件 0 | 退出 1，容器、卷、BinderFS、两组 cgroup、管道、运行单元均已回收。完整 75 次、集成 65 次、分阶段 37 轮 |
| 22:37–22:39 · I11q 主机 | 统一 lint、JDK 17、LLVM、r2 网络管理原始源码 | Debug CTest 2 项通过，Python 301 项中 298 项通过、3 项缺私有输入跳过 | 启动零新增。尚未改唤醒流程 |
| 22:40–22:45 · I11r 主机 | I11o 在进入 Dozing 后收到唤醒，I11p/q 则在唤醒后超时休眠。新增休眠反例，旧版少一次唤醒。首次候选中 3 个子例预期漏记复核和回执，补齐后桌面与握手 33 项通过 | 按独立意见增加二次确认、同 PID 启动时刻变化与乱序拒绝。首次模拟未处理替换 PID 999，补模拟后 33 项通过 | 主机检查，不新增启动。保持 55 秒前台时限、2 秒请求窗口和 250 毫秒确认时效 |
| 22:46 · I11r 封装 | I11q 镜像只换 boot.sh `749e7185…`、welcome.sh `28059af3…` 和 health.sh `a6f608ed…` | 镜像 `085320a1…`，回读内容与元数据、差异及层关系通过 | 暂存回收，未启动 |
| 22:46–22:47 · I11r 冷启动 | 同版运行器。早期网络检查通过。22:47:26 已达 500 个任务，22:47:40–41 触及 504。SystemUI 996 报 `thread constructor failed`、SIGABRT，重启为 1771。身份检查在前台第 296 行拦截。日志窗口不足，未复核完整启动过程 | 主峰值 504、任务事件 4、内存 976412672、内存 max 0、OOM/kill 0。辅助 6、8331264、事件 0。只读观察因高负载未取得窗口，退出后再次采样报 `tag: unbound variable`，另从报告独立核对回收 | 退出 1，容器、卷、BinderFS、两组 cgroup、管道和运行单元均已回收。完整 76 次、集成 66 次、分阶段 37 轮。待错开七包恢复和高峰 |
| 22:47–22:49 · I11r 主机 | 锁定清单、统一 lint、JDK 17、同版 LLVM 与 r2 网络源码、sanitizers 预设 | Python 304 项中 301 通过、3 项缺私有输入跳过。Debug 与 sanitizers 各 2 项 CTest 通过 | 不新增启动。主机结果未覆盖 Android 线程限额 |
| 22:49 · I11s 余量前测与封装 | 旧脚本缺少恢复前的余量检查，预期断言失败。保留开机完成后最短 15 秒延迟，在 30 秒内等待主 cgroup 至少有 32 个空位。主机 5 项通过。以 I11q 为父层，仅替换 3 个脚本，与 I11r 相比仅 boot.sh 改为 `347280d4…` | 候选 `5c5be85d…`，回读内容、权限、镜像配置与层关系通过。32 个是本轮试验参数，尚无持续余量保证 | 暂存回收，未启动 |
| 22:49–22:51 · I11s 冷启动 | `bash run.sh` 调用相同的 `--check`。早期 network_management 存活，系统进程 540。四组 permission_checker 和 UID 1073 的三项网络查询获准，7 包已恢复。22:50:39 峰值 501；22:50:54–55 再次达到限额 | 主实例 pids.peak 实读 505，配置仍为 504，事件 3；内存 960368640、max 0、OOM/kill 0。辅助 6、8278016、事件 0。原 SystemServer 540 的 587 线程报 `thread constructor failed: Try again` 并 SIGABRT。重启后有 11 条系统进程 FATAL，首个重启进程在 ConnectivityServiceInitializer 报 `Already called by AID_SYSTEM`。前台第 352 行超时，未进入桌面 | 退出 1，22:51:51 独立复核容器、卷、BinderFS、两组 cgroup、管道和运行单元均已回收。完整 77 次、集成 67 次、分阶段 37 轮。单次采样不足以防止后续峰值。优先对照原生栈、恢复各包时刻与线程分布 |
| 22:50–22:52 · I11s 主机 | 当前代码 `build/venv/bin/python tools/check.py --lint`，含 11 项 r2 源码差分 | 退出 0，Python 305 项中 302 通过、3 项私有输入跳过，Debug CTest 2 项通过。原生代码与 I11r 的 sanitizers 验证相同 | 不新增启动。最后台账与交接说明未纳入本次 lint |

#### 本轮可核对的输入

I11s 私有镜像 ID 为 `sha256:5c5be85d18c650e357238e668cf4784ca719af6243b688333b36f2f82f2eab62`。父镜像 I11q 为 `sha256:aa2d268d68a27111d575f34b78ddd1ce403bdfec8b65cbece208f8a752a1954e`。服务管理器为 `369140fffb9455a97cbb2336e13ae35b5dd62e5b512940d9c718a974a1fc2129`。I11s 的 boot、welcome、health 脚本摘要依次为 `347280d4eac405d122b7dcb4f86e073bb36d2c42851a52f1c1fbadaf2fabe992`、`28059af37938422fa918f1f95221957340e82cdeb2f38cdd92d9dfb1afad0e12`、`a6f608eddcded61eacfc17e0cb5cd1fc680809b6294d1b3a8b326822e28393d3`。四轮共用的私有监督脚本摘要为 `1d6ca23d822185b54e69d75fbf4ab4a89397d6d0e8eec5a33573d7520a726624`，各轮运行入口与观察器另存于私有清单。

I11s 首轮 PID 与启动时钟为 zygote 448/149002961、zygote64 505/149003239、SystemServer 540/149003501、SystemUI 982/149004717、Launcher3 1114/149004815。原进程未保留至末次检查。无合格截图、开机属性归档、首末网络归属或本轮完整解锁证据。曾实读峰值高于配置 1，未确认内核计数原因，保留原数值。

## 2026-12-25 至 12-26 · Issue #8 分批恢复与桌面复验

沿用 I11q 服务管理器与父镜像、空白 tmpfs、断网、同一对 CPU、主实例 1.95 核 / 1008 MiB / 504 任务和 BinderFS 辅助实例 0.05 核 / 16 MiB / 8 任务。时间按北京时间，封装与运行分别记录。GitHub #8 开放，看板 In Progress，正文仍停在 I10w，未查到当前分支 PR。本次延续未提交工作区，未改远端。

| 时间与任务 | 操作和输入 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 12-25 23:17–23:18 · I11r/s 只读复核 | 只取崩溃栈的线程、模块和符号，对照主 cgroup 首个任务限额采样与 I11o 的启动事件 | I11r 996/1109 RenderThread 经 ANGLE 写入 libEGL 的 egl_cache_t::setBlob。I11s 540/587 PowerManagerSer 在 libgui 的 AsyncProducerListener::onBufferAcquired 调用 AsyncWorker::post。两栈创建线程的位置不同。首个限额采样距 500 任务采样约 14、15 秒，两轮均新增 18 个 acore 线程，SystemUI 由 51 增至 58、59。I11s 还采到 10 个 Contacts 线程。旧日志能核对七包顺序，无逐包时间戳，不能认定单一包导致崩溃 | 只读，未读报告正文。完整 77 次、集成 67 次、分阶段 37 轮 |
| 12-25 23:18–23:19 · I11t 前测 | 独立测试 Agent 设计动态压力、回读与末包反例。旧脚本在模拟时钟第 15 秒一次恢复全部七包。保持先恢复再唤醒和原前台时限 | 旧脚本 6 个断言失败。改为逐包前和末包后各核对两次，间隔 1 秒，共用 30 秒窗口，预留 32 个任务，联系人提供者排最后并预留 50 个。保持最短 15 秒延迟。启停均核对命令退出码与包名。启动与握手 26 项通过，锁定清单通过 | 主机对照，启动零新增。余量阈值为本次试验值 |
| 12-25 23:20 · I11t 封装 | 本机首次准备脚本引用了旧目录，生成失败，纠正后重跑。核对 I11s 回收及父镜像。仅替换三个桌面脚本，相对 I11s 只改 boot.sh | boot.sh 为 `ed3b3a73e01a7bdfac8995be30ddc56108d9c2087a80202a94951ee46af1f24b`，候选 `sha256:0937f239509c09f34d1d1153789adab7ccd0ca3c5fa9013bcc6040447fbef13d`。回读、元数据、差异、配置、层关系通过 | 暂存容器已回收，未启动 |
| 12-26 00:03–00:04 · I11t 主机 | 使用项目 JDK 17 与 LLVM，运行应用绑定 16 项、DropBox 9 项以及 CMake 配置、构建和 ctest 的 sanitizers 预设 | 25 项定向回归和 2 项 CTest 通过。补齐停用失败、瞬时回落、末包持续高压和读数异常用例后，首次模拟有两个子例在首包前失败。Bash 的 SECONDS 仍随真实时钟前进，换成独立模拟时钟后连续两次各 7 项通过 | 未另启设备。Docker 复拍与主机并行 |
| 12-26 00:02–00:06 · I11t 冷启动 | 私有 `bash run.sh` 调用 `bash run-i10l-observed.sh "$image" --check`。监督脚本同 I11s，入口 `ab4deac5…`。开机脚本计时 58、59、60、61、62、63、70 秒逐包回读成功，上滑一次。宿主计时 82 秒到桌面（458 个任务），234、235 秒复查（422 个任务）。两次 720×1280 截图摘要 `fee5459f…`、`c9a6449b…`，文件时间相隔 150.824 秒 | 退出 0，三次前台、解锁、原身份检查通过。主实例峰值 486，任务事件 0，内存峰值 1056964608 字节，内存 max 196，OOM/kill 均 0。辅助峰值 6、8007680 字节，事件 0。未触发补唤醒。DropBox 目录可读，未见 system_app_crash 文件 | 00:06:17 独立核对容器、卷、BinderFS、两个 cgroup、FIFO、运行单元均已回收。累计完整 78 次、集成 68 次、分阶段 37 轮 |
| 12-26 00:04–00:07 · I11t 主机与预审 | 当前代码运行 `build/venv/bin/python tools/check.py --lint`，JDK 17、LLVM、同版 r2 网络管理源码 | 退出 0，Debug CTest 2 项、Python 307 项中 304 通过，3 项缺私有库或 EGL 跳过。独立工作区预审指出在途进程替换、停包时点与提前启用未拦截，睡眠场景和共享时限反例待补 | 未另启设备。独立预审未绑定新提交 |
| 12-26 00:06–00:07 · I11t 只读交叉复核 | 按原 SystemServer 的 am_proc_start 和 am_proc_bound 逐 PID 匹配。核对同版 Zygote、平台权限与 Shell 清单 | 33 个启动事件中 32 个匹配绑定。唯一未匹配为 shell 1659，两条 JNI 记录对应一次 SIGABRT。失败为 `capset(inh=1000800000)` EPERM。源码中虚拟机组附加 SYS_NICE，普通能力才与有效掩码求交，现行实例无 SYS_NICE。保留原边界。Java FATAL、attach 空引用、已知权限与 offload 注册空引用为 0。另见 WebView 固定文件和 Launcher3 统计回调各一次非致命空引用，SystemUI 查询 tethering 被拒 974 次 | 只读，计数不变。无扩大权限。下轮补停包与输入时序检查 |

I11t 原身份 PID / 启动时钟为 zygote 488/149437092、zygote64 560/149437557、SystemServer 591/149437866、SystemUI 1054/149439226、Launcher3 1191/149439336。开机与 dev.bootcomplete 为 1，动画 stopped 且退出标志为 1，阶段 1000。Keystore 空通知拒绝、派生通知允许。四项 Framework 服务归 591。root 查询 dnsresolver 返回空且审计拒绝，系统 UID 首末均确认 netd、dnsresolver 归 383/149437002。早期与首末网络管理均为 alive，UID 1073 的网络栈 1094 登记第四个回调。

电话 1129、SE 1128、QuickSearchBox 1523、acore 1814、Contacts 1559/1837、android.process.media 1463 均绑定。四组 permission_checker 与网络栈 netstats 查询均获准。音频服务由 794 注册。按 UID 10022 和启动原因，android.process.media 由 DownloadProvider 拉起。恢复的独立媒体模块 com.android.providers.media.module 为 UID 10091，未见独立进程启动，不能用下载提供者的绑定替代。

### 12 月 26 日 · 确认期间的进程与恢复时限

| 时间与任务 | 操作和输入 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 00:08–00:09 · I11u 反例与封装 | 旧版有 7 项子例失败。包括等待确认期间更换 PID 或复用 PID、熄屏窗口冲突、停包未完成时已开机、提前启用。加入独立睡眠条件、查询失败及累计时限反例 | 首次唤醒前、补唤醒和上滑的请求前及确认后复核五个原进程，再计算时效。停包完成后检查属性为空，恢复前检查仍然停用。桌面、握手、启动 41 项通过。I11q 父镜像更换脚本并核对差异和回读。boot `8700f482…`、health `11c0bb32…`，候选 `8523c2ced9624dc06a5636192d622ac830f9b19bace4c6bd66663b92c54e49bc` | 暂存回收，启动零新增 |
| 00:10–00:11 · I11u 冷启动 | 同版监督脚本与 `--check`。00:11:03 恢复前任务峰值已达 504，未触发任务限额。停包时开机完成属性仍为空，未见 Pre-boot of 日志。原系统进程 545 到阶段 1000，网络早期检查、第四个回调、派生通知和四组提供者查询通过。七包在第 50、63、64、65、66、67、78 秒启用。期间权限控制器多次启停 | `timeout restore foreground`，退出 1。启用联系人后未能在共用 30 秒内完成末次余量检查。未唤醒或复拍，媒体探针检查到实例已退出，未执行。主峰值 504、957743104 字节，辅助 6、7516160 字节，任务事件、内存 max 和 OOM/kill 均为 0。仍有一次 shell SIGABRT | 00:22:23 独立复核容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元已回收。累计完整 79 次、集成 69 次、分阶段 37 轮 |
| 00:11–00:13 · I11u 主机 | 增加熄屏空窗口正例与其他窗口反例后统一 lint | 退出 0，Debug CTest 2 项、Python 308 项中 305 通过，3 项缺私有输入跳过 | 未另启设备 |
| 00:22–00:23 · I11v 前测 | 对照 I11t/u 线程及进程时序。按两次停顿 13 秒和 11 秒模拟，加入末包滞后及多包累计超时。I11u 对照两例不通过。首版模拟误将各包均设成高压，预期相差一秒和一次启用，改按实测间隔分别建模并复算累计时限 | 余量仍为 32、联系人 50，每次等待上限 30 秒，七包与末次复核共用 60 秒，前台独立的 55 秒时限未改。启动 8 项、锁定清单通过。复核 r2 Content.java 和 MediaProvider.getType，仅查询空白实例图片集合 MIME 类型，无条目读取 | 未另启设备 |
| 00:23 · I11v 封装 | 仍以 I11q 为父层，核对 I11u 回收。与 I11u 相比只改 boot.sh 为 `03b7247c2ac8dee500acf946ad5a1d879f91e6f3be8f5cb6499b26289ce0942e`。health 为 `11c0bb326b957283f73af303751b526fe3f6d511402106e4fd62dcf3f5a43df9`，welcome 同 I11s | 候选 `sha256:5096c83a56c7a3d62dfb82090c2f8b20d04436f67ec1c79016fcdc7a7dd4aeb7`。元数据、内容、差异、配置及父层关系通过 | 暂存容器已回收，启动零新增 |
| 00:23–00:28 · I11v 冷启动 | 私有 `bash run.sh`（`69ac4682…`）仍调用 `bash run-i10l-observed.sh "$image" --check`。停用 12 包后确认完成属性为空，未见 Pre-boot of。开机脚本计时 54、55、56、57、58、59、66 秒恢复七包。一次上滑，无补唤醒。宿主 77 秒到 Launcher3（473 个任务），229、230 秒复查（420 个任务）。两张 720×1280 截图摘要 `42608a1c…`、`528c65c0…`，文件时间间隔 150.903 秒 | 自动桌面检查退出 0，三次身份、解锁、窗口检查通过。主峰值 484、1018716160 字节，辅助峰值 6、7741440 字节。两组任务事件、内存 max、OOM、OOM kill 和组 kill 均为 0。DropBox 目录可读，无 system_app_crash 文件。另行核对的应用绑定仍失败 | 00:28:01 复核容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元均已回收。累计完整 80 次、集成 70 次、分阶段 37 轮 |
| 00:25–00:27 · I11v 同轮媒体探针 | 首拍后另在同一实例核对网络模式、镜像、实例标签、空白 tmpfs 和连续两次任务数低于 440。按 r2 同版源码，仅请求 `content gettype --uri content://media/internal/images/media --user 0`，不查媒体条目。前两次不同参数顺序均退出 0 但无可核验 MIME。随后只读检查启动器及 JAR，按等号解析 classpath 失败，前置检查退出 17。改按 init 的空格三列读取三个类路径并设置 ART 环境，探针 `d3cf6664…` | 00:27:03 调用方 2834 查询 activity 获准，命令退出 0 但出现 `Error while accessing provider:media` 和 `java.lang.NullPointerException`，没有预期的 `Result: vnd.android.cursor.dir/image`。独立媒体模块实际启动并绑定。未捕获客户端异常栈，不能认定另一进程的异常就是 MIME 失败原因 | 同一次启动，无新增。未读取图片、报告正文或派生数据 |
| 00:24–00:26 · I11v 主机 | 锁定清单、项目 JDK 17、LLVM、同版 r2 网络管理源码，`build/venv/bin/python tools/check.py --lint`，CMake 配置、构建和 CTest 的 sanitizers 预设 | lint 退出 0，Python 309 项中 306 项通过，3 项缺私有库或 EGL 输入跳过，含 11 项 r2 差分。Debug 与 sanitizers 各 2 项通过 | 无新增启动，未运行远端 CI |
| 00:28 · I11v 只读复核 | 按 556 写出的启动和绑定事件、UID 包组、服务查询与异常 PID 交叉核对 | 37 个启动事件有 35 个匹配绑定。下载提供者 android.process.media 1431、独立 MediaProvider 2851 均绑定。shell 1626 因 capset EPERM 中止。相册选择器 2868 在 PhotopickerDeviceConfigReceiver 广播启动时两次查 activity 被拒，主线程在 attachApplication 出现空引用，随后 handleApplicationCrash 也为空，唯一 Java FATAL 属于该 PID。两者均未绑定 | M1-03 保持未通过。下一步复核相册选择器单包身份与已发布服务查询，再隔离 MIME 客户端异常。无新增启动 |

I11v 原始 PID / 启动时钟分别为 zygote 464/149567812、zygote64 529/149568193、SystemServer 556/149568439、SystemUI 1009/149569699、Launcher3 1130/149569798。阶段 1000，sys.boot_completed、dev.bootcomplete、service.bootanim.exit 均为 1，init.svc.bootanim 为 stopped，ro.cm17.boot_server 为 556:529:149568439。用户 0 已解锁。Keystore 空通知拒绝，派生通知允许。

activity、network_management、netstats、connectivity 均归 556。root 单次查询 dnsresolver 被拒，系统 UID 首末分别核对 netd 与 dnsresolver 同属 365/149567723，早期和首末网络管理均报告 alive。网络栈 1054 查 netd、dnsresolver、netstats 获准，登记第四个回调，未再出现已知 offload 注册空引用。四组 permission_checker 查询均获准，电话 1094、SE 1093、QuickSearchBox 1451、acore 1816、Contacts 1507 和 1836 均绑定，音频两服务注册者为 753。另有 Launcher3 和媒体模块统计注册以及 WebView 的非致命空引用。SystemUI 的 tethering 重复拒绝仍在。以上结论只适用于本轮裁剪配置。

## 2026-12-26 · Issue #8 相册选择器与集合类型

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 00:35–00:43 · I11w 前测 | 复核 I11v 空白包表、DE 属主、启动原因和查询审计。独立测试 Agent 在原有 16 项上增加两项，覆盖动态 UID、完整快照、已发布句柄、服务边界、审计和目录异常 | 133 行中 UID 10095 仅对应 com.android.photopicker，版本码 37，来源 @system，DE 属主 10095、模式 0700。同版清单声明 PhotopickerDeviceConfigReceiver。原 556 发布 activity，PID 2868 被拒两次。旧实现 17 项通过，已发布 activity 正例失败，四个应用 UID 均复现。原版 lint 的 Python 307 过、1 失败、3 跳过，Debug CTest 2 项过 | 上一轮回收与配额前置已复核，未启动。累计完整 80 次、集成 70 次、分阶段 37 轮 |
| 00:41–00:43 · I11w 源码对照 | 旧暂存缺少原始策略头，本机 sed 替换语法错误，后一次管道截断退出 141。改核对编译目录和定点源码 | 旧编译策略头去掉 13 个模式宏后与仓库逐字节一致。I11q 应用头与修复前工作区摘要相同。r2 ActivityThread.java 第 9638 行调用 attachApplication。IContentProvider.java 第 63–66 行默认 getType 先取调用 UID 的首个包，须再取客户端栈验证 | 只读，无新增启动 |
| 00:43–00:44 · I11w 主机修复 | 为选择器单列 ActivityOnly，仅允许已发布的 activity，仍要求完整 UID 包组、用户 0 系统来源、可信 DE 目录和审计成功 | 锁定清单通过，原生查询测试含两项新用例和可选 I10a 包表及 DE 快照共 19 项通过。I11v 四项输入复核与 r2 清单一致 | 未新增启动 |
| 00:44–00:45 · I11w 构建与封装 | 首次本机校验误将旧脚本当作封装后输入，断言拦截。按 I11v 前后摘要对照并直接回读镜像三脚本。基于同版 r2 源码、当前 second-stage.patch 的管理器部分及 offline_dns.py 重新生成 | 除应用头 `a4727ab86544ce34c9e20a948fff13b8cfb3dc0cd4f4ce749750959eb7e90510`，其余管理器输入与 I11q 逐项相同。导出、依赖一致。二进制 `53522d789f71aac8ec26978d529a054bfc8f8447ea056635cc95f54f897af24e`。I11v 只换该文件，元数据、差异、配置、层关系和脚本回读通过，候选 `sha256:2a236d84bcf0298676b9231f2f0196d92557cb02815869f70abb13c01d233462` | 暂存容器已回收，未启动 |
| 01:02–01:07 · I11x 冷启动与复核 | 使用 I11w 候选和新的独立目录。116 秒到达 Launcher3，268、269 秒复拍。相册选择器本轮没有自然启动。五个原进程、阶段 1000、用户 0 解锁、网络栈第四个回调、四项 Framework 服务和媒体进程绑定均通过。34 个启动事件中 33 个匹配绑定，唯一未匹配为 shell。Java FATAL 为 0 | 自动桌面退出 0，主实例峰值 499 个任务、1056964608 字节，任务事件 0，OOM 与 kill 为 0，但 `memory.events max=380`，不能作为零内存限额验收轮次。辅助峰值 5 个任务、5853184 字节。容器、卷、BinderFS、cgroup、FIFO 和运行单元均已回收 |
| 01:09–01:13 · I11y 冷启动与桌面验收 | 使用同一候选和新的独立目录。72 秒到达 Launcher3，223、225 秒复拍，截图相隔约 150 秒。原 SystemServer 561、双 Zygote 457/524、SystemUI 1007、Launcher3 1132 的 PID 与启动时刻保持，阶段 1000、用户 0 解锁、派生通知允许、网络栈第四个回调和四项 Framework 服务归属通过。下载提供者 PID 1433 与独立 MediaProvider PID 2804 均绑定。37 个启动事件中 36 个匹配绑定，唯一未匹配为 shell 1621 | 自动桌面退出 0，主实例峰值 485 个任务、853893120 字节，任务和内存限额事件、OOM、OOM kill 和组 kill 均为 0。辅助峰值 6 个任务、7929856 字节。两张 720×1280 截图摘要 `f46e740c…`、`0fc4f024…`。容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元均已回收 |
| 01:12–01:20 · I11y 相册选择器与集合类型 | 首拍后仅查询 `content://media/internal/images/media` 的集合 MIME，不读取媒体条目。root 客户端退出 0 但出现 `Error while accessing provider:media` 和 `java.lang.NullPointerException`，没有 `Result: vnd.android.cursor.dir/image`。UID 2000 的容器执行路径未能启动，未取得独立调用方结果。相册选择器 UID 10079、版本码 37、来源 `@system`，广播启动 PID 2821 并完成绑定，未出现 attach FATAL，只有其他未授权服务查询被拒 | MIME 结果仍未达预期，不能把 root 客户端异常归因于 MediaProvider。shell 的 capset EPERM 仍使一个启动事件未绑定。I11y 的真实桌面证据通过，但 M1-03 保持未通过 |
| 01:27–01:31 · I11z 独立调用方前测 | 使用同一候选和新的独立目录，准备在首拍前验证 UID 1000/2000 的 shell 启动路径。开机脚本在 `sys.boot_completed` 已为 1 时仍在停包完成检查处退出，未生成首拍，未执行 MIME 查询 | 退出 1。主实例峰值 438 个任务、1056964608 字节，任务事件 0、OOM 和 kill 为 0，`memory.events max=1077`。辅助峰值 6 个任务、13553664 字节。容器、卷、BinderFS、两个 cgroup 和运行单元均已回收。没有新增绑定或 MIME 证据 |

## 2026-12-26 · Issue #8 独立调用方与 shell 启动

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 00:46–00:51 · I11w 冷启动补录 | 08:37 回查 I11w 至 I11z 各自的运行标记、主报告、结束状态及回收。I11w 构建后另有一次实际启动，独立于 I11x。87 秒到桌面，242、246 秒复查，原 SystemServer 623 | 自动桌面退出 0。主峰值 485 个任务、1056964608 字节，内存 max 462，任务事件及 OOM、kill 均为 0。辅助 6 个任务、5189632 字节，事件 0。root 2707 查询 activity 获准，命令退出 0，异常栈落在 r2 IContentProvider.java 第 65 行，未得到 MIME。系统用户调用退出 1，未到 PID 标记 | 四轮容器、卷、BinderFS、两个 cgroup、FIFO、运行单元均已回收。I11v 后完整与集成各增加四次，I11z 后应为完整 84 次、集成 74 次、分阶段 37 轮。更正旧交接的 83、70、37 |
| 08:37–08:40 · I12a/b 前置 | 核对 r2 Content.java，命令会捕获异常并打印，退出 0 不足以判定成功。I11y 空白包表中 UID 1000 有含 android 在内的十个系统包，2000 仅有 com.android.shell。拆分 root 隔离检查、类路径读取和非 root 调用 | I12a 生成脚本误带旧运行单元，已有报告保护阻止重复启动，旧 observer.log 与 operation.log 被覆盖。复核 I11w 原报告、状态、采样与回收记录仍在。I12b 本地副本末尾多一个换行，校验拒绝。按 I11w 仅替换目录名后逐字节比对，修正本机生成，另选新目录 | 两次均未启动容器，运行单元已退出。未更改镜像、配额或宿主权限。累计 84、74、37 |

## 2026-12-26 · Issue #8 MIME 独立调用方复验

沿用 I11w 候选镜像和原配额，在 NAS 新建 `i12d` 独立空白断网目录。探针只调用 `content gettype` 查询 `content://media/internal/images/media` 的集合 MIME，不读取媒体条目。UID 1000 与 UID 2000 分开执行，分别核对包组、调用者 PID、应用查询审计和命令退出结果。

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 09:58:21–10:02:37 · I12d 冷启动与 MIME 调用方隔离 | 使用候选 `sha256:2a236d84bcf0298676b9231f2f0196d92557cb02815869f70abb13c01d233462` 和新的空白目录。先按 I11w 启动器完成桌面检查，再在首帧生成后执行 UID 1000、2000 的集合 MIME 查询 | 82 秒到达 Launcher3，234、235 秒复查，自动桌面检查退出 0，首末网络管理存活和隔离检查通过。主实例峰值 483 个任务，任务上限事件为 0，`memory.events max=308`，OOM、OOM kill 和组 kill 均为 0，因此不计入零内存限额验收。UID 1000 包组共 10 个，包含 `android`。其调用方审计为 `find package allowed=1` 和 `caller find activity allowed=1`，命令退出 0，但服务端在 `PermissionCheckerManager.checkPermission` 的空对象处抛出 `NullPointerException`，没有 MIME 结果。UID 2000 仅有 `com.android.shell`，`caller find activity allowed=0`，命令同样退出 0 并在 `getContentProviderExternal` 空对象处失败。两条路径均没有 `Result: vnd.android.cursor.dir/image` | 初始后台探针的路径匹配写法错误，结束后返回 2。未重启 Android，直接在同一存活实例上用修正探针取得上述调用方结果。容器、卷和运行单元已回收，最终无残留。完整冷启动累计 85 次、集成 74 次、分阶段 37 轮 |

I12d 后主机收尾中，`aosp/verify.py lock`、Debug CTest 2/2、`git diff --check` 和文档链接、脚本语法定向测试 4/4 通过。`tools/check.py --lint` 的完整重跑仍有两个接手前工作区错误，分别是 `test_shell_receiver_requires_single_system_package_and_published_activity` 的原生断言中止，以及 `test_shell_vm_capability_only_skips_a_confirmed_absent_bit` 调用不存在的 `shell_vm_capability`。本轮没有修改这两处实现，未将该 lint 结果记为通过。

随后只读核对同版 r2 源码。`ContentProvider.getType` 先调用 `PermissionCheckerManager.checkPermission`，而该管理器构造时从 `Context.PERMISSION_CHECKER_SERVICE` 获取 `IPermissionChecker`。I12d 的 UID 1000 调用已完成包组和 activity 审计，仍在该管理器内部空指针，因此下一步应核对 provider 侧权限检查服务的发布和注入链路，不能再把问题归因于 root 调用缺少包名。

## 2026-12-28 · Issue #8 媒体集合类型对照

**补录与计数更正**　12 月 26 日的 I12d 记录漏掉了 I12c 的完整启动，集成计数也没有递增。12 月 28 日按独立运行标记、两条 Docker 启动事件、主实例 ID 和清理回执复核。I11w 至 I11z、I12c 和 I12d 是同一 I11w 集成镜像上的六个不同实例，容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元均已回收。I12a、I12b 无主报告，未启动。以 I11v 的 80、70、37 为基准，I11z 后为 84、74、37，I12c 后为 85、75、37，I12d 后应为**完整 86 次、集成 76 次、分阶段 37 轮**。上表保留当时的原始计数。

- 12 月 26 日 08:40:39–08:46:00，I12c 在 122 秒到达桌面，275、276 秒复查，桌面退出 0。主峰值 503 个任务、1056964608 字节，内存 max 740，任务限额、OOM、kill 均为 0。辅助峰值 6 个任务、14761984 字节，事件 0。UID 1000 客户端 PID 2865 的 activity 查询获准，命令退出 0、探针退出 3，无 MIME。媒体 UID 10100、PID 2881 的 activity 允许、permission_checker 拒绝。I12d 换成 UID 10087、PID 2943 仍然如此。两轮同一进程的日志均有服务查找失败及 PermissionChecker.java 第 315 行、ContentProvider.java 第 325 行。

**同版源码与失败路径**　在私有参考树核对 `android-17.0.0_r2`，frameworks/base 为 `008444ab4b0b`，packages/providers/MediaProvider 为 `09e526d23570`。下列行号均指该版。

1. PackageManagerService.java:1881 调用 PermissionManagerService.create，后者在 190–191 行分别发布 `permissionmgr` 和 `permission_checker`。I12c/d 的 UID 1000 注册审计允许，其他提供者已取得检查器。ActivityManagerService.getCommonServicesLocked（3613 行起）经 bindApplication 传入 ActivityThread.java:1475 的服务缓存只包含这两项中的 `permissionmgr`。
2. SystemServiceRegistry.java:1786 注册按 Context 缓存的 PermissionCheckerManager。构造器在 PermissionCheckerManager.java:88–92 对 `permission_checker` 调用 getServiceOrThrow，再由 IPermissionChecker.Stub.asInterface 取接口。未预注入时须由提供者进程请求服务。I11w 的 [直接查询](../../aosp/container17/diagnostic/offline_dns.py)对独立媒体包返回空句柄。ServiceManager.java:175 抛出 ServiceNotFoundException，CachedServiceFetcher 在 2911–2931 行捕获后返回 null。空的是管理器对象，日志中的 No service published 不能证明全局未注册。
3. Content.java:516、615 通过外部提供者调用 getType。IContentProvider.java:64–66 以调用 UID 的首包构造归因信息，ContentProviderNative.java:529、141 经 GET_TYPE_TRANSACTION 传给提供者。对 UID 1000，ContentProvider.java:888 的首道判断短路通过，跨进程调用仍在第 325 行检查 GET_ANY_PROVIDER_TYPE 以决定是否清除调用身份。第 969 行传入提供者 Context，PermissionChecker.java:315 对空管理器调用 checkPermission，尚未执行媒体类型分派。
4. LocalUriMatcher.java:171 将 `*/images/media` 匹配为 IMAGES_MEDIA。MediaProvider.java:5071–5073 返回 Images.Media.CONTENT_TYPE，MediaStore.java:3956 定义为 `vnd.android.cursor.dir/image`。只查询用户 0 的 `content://media/internal/images/media`，不请求条目、文件或报告正文。

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 14:46–14:50 · 主机差分 | 接手工作区已有媒体专用规则和另一组 shell 变更。将媒体包识别合并为一次精确匹配，补充动态 UID、审计原文与相近服务名断言。对比 I11w、只含媒体变更的副本和工作区 | 首次私有对照漏配 composer_inputs 搜索目录，修正后 I11w 在 permission_checker 正例断言失败，媒体候选及工作区通过，绑定测试 20/20。仅允许已发布的 activity、permission_checker，收回原通用组的 uri_grants、device_lock、device_policy。保留包组、系统来源、DE 属主、审计和原服务操作检查 | 主机对照无启动。未变更 Framework、提供者或容器能力 |
| 14:48:34–14:55:29 · I12e 原镜像复现 | 新空白、断网、只读根目录，I11w 镜像 `2a236d84bcf0`。沿用原监督和 1.95 核、1008 MiB、504 任务及 0.05 核、16 MiB、8 任务。首帧后核验包组、DE 目录及余量，438 个任务时用 UID 1000 调用 | 127 秒到 Launcher3，281、285 秒复查，截图相隔 153.5 秒。原 SystemServer 838，阶段 1000、解锁、派生允许、网络回调 4 和首末存活通过。客户端 3005 的 activity 和包查询获准。媒体 UID 10086、PID 3022 已绑定，activity 允许，permission_checker 拒绝。相同 PID 记录服务查找失败及第 315、325 行的空引用。命令退出 0，无结果，探针退出 3。36 次启动匹配 35 次绑定，仅 shell 1987 未绑定 | 桌面退出 0。主峰值 486 个任务、1056964608 字节，内存 max 769，不计零限额验收。辅助 6 个任务、13647872 字节。任务限额、OOM、kill、组 kill 均为 0。容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元均已回收。累计 87、77、37 |
| 14:55:45–14:56:16 · I12f 增量构建与封装 | 从 I11w 原输入仅替换媒体规则，排除工作区另有的 shell UID 路由及 Zygote 改动。重生成后 Access.cpp、ServiceManager.cpp、main.cpp、策略头和服务清单与 I11w 一致，媒体策略头摘要 `1463dd518bcf` | 只替换 /system/bin/servicemanager，二进制 `0a077b28910bd3a93964d620bd6e0abaf2ba08573517c1908bea304625285288`，候选镜像 `sha256:c90d177de4dbfd73f2c5018caf24f71af9aa552f1113220ca5f94cff873d9132`。导出符号、依赖、属主、模式、内容回读、三份桌面脚本、配置和单层增量核对通过 | 编译和封装单元退出，未启动的暂存容器已删除，无遗留卷。零新增启动，累计 87、77、37 |
| 14:56:34–15:02:52 · I12g 首次通过集合类型 | I12f 镜像，新空白断网目录，原配额。除目录和镜像摘要，启动器及探针与 I12e 一致。首帧后 17 秒，427 个任务，UID 1000 客户端 2982。包查询和 activity 审计允许。媒体 UID 10079、PID 2998 以单一系统包取得 activity 和 permission_checker | 唯一结果 `Result: vnd.android.cursor.dir/image`，无异常，探针与桌面均退出 0。查找失败和权限检查空引用均为 0。128 秒到桌面，282、283 秒复查，间隔 151.8 秒。原双 Zygote 542/729、SystemServer 790、SystemUI 1314 和 Launcher3 1440 均保持。阶段 1000、解锁、派生允许、网络回调 4 和首末存活通过。下载进程 1731、独立媒体 2998、选择器 3015 绑定，37 次启动匹配 36 个绑定，仅 shell 1930 未绑定 | 主峰值 484 个任务、1056964608 字节。内存 max 558 的末次变化采样在 14:59:56，早于首帧 15:00:09 和查询 15:00:26，最终仍为 558，不能计入零限额验收。辅助 6 个任务、7733248 字节。任务限额、OOM、kill、组 kill 均为 0。两容器、卷、BinderFS、两个 cgroup、FIFO、运行单元均已回收。累计 88、78、37 |
| 15:03:08–15:09:13 · I12h 独立复验 | 同一 I12f 镜像与原配额，新空白断网目录。仅加读查询前后的内存 max。首帧后 17 秒，431 个任务，UID 1000 客户端 2934 包查询与 activity 审计通过。独立媒体包 UID 10089、PID 2950 获准查询 activity 和 permission_checker | 再次只返回 `Result: vnd.android.cursor.dir/image`，命令、探针、桌面均退出 0。权限检查器异常、Java FATAL 为 0。128 秒到桌面，282、283 秒复查，截图相隔 150.8 秒。原双 Zygote 511/667、SystemServer 714、SystemUI 1229、Launcher3 1346 身份保持。阶段 1000、用户 0 解锁、派生允许、四项服务归属、网络回调 4 和首末 INetd 存活通过。下载进程 1624、媒体 2950、选择器 2967 均绑定，37 次启动匹配 36 个绑定，shell 1843 的 capset 仍失败 | 任务峰值 499，内存峰值 1056964608 字节，查询前后与结束时内存 max 均为 805，不计零限额验收。辅助 6 个任务、8306688 字节，事件 0。任务限额、OOM、kill、组 kill 均为 0。两容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元已回收。累计 89、79、37 |

**验证边界**　I12e、I12g、I12h 首末网络快照中 netd 和 dnsresolver 分别同属 PID 519、443、406。三轮只改动本任务副本，未更改宿主权限和网络访问。两轮 MIME 成功不覆盖 UID 2000、条目访问、完整应用集或零内存限额验收。M1-03 保持未勾选。Issue #8 仍开放，看板为 In Progress，未发现开放 PR，未改远端状态。

**主机收尾**　指定同版网络管理源码后，锁定清单、lint、r2 网络管理 JVM 对照、Debug 与 sanitizers CTest 各 2/2、差异检查通过。逐项核对测试矩阵和本次日志，基础 Python 303 项加上 11 项 r2 JVM 差分，共 314 项。其中 311 项通过，原始私有库与 EGL 输入缺失跳过 3 项。矩阵的基础合计已排除另计的 JVM 差分。I12f 的实际构建输入另跑 19 项适用绑定用例和原 shell 拒绝反例，均通过。独立会话验证和审查未覆盖。

## 2026-12-28 · Issue #8 延迟启用媒体包

**编号与计数**　私有候选原名 I12i。NAS 上已有 I12i、I12j 两轮 I12f 对照。两轮的启动器、探针在归一化目录后均与 I12h 一致，原始启用顺序和镜像摘要也与 I12f 相符。各自有独立的运行标记、两次容器启动和两次销毁记录。补录这两轮后，将延迟候选放在新目录 **I12k**。下表累计依次为完整冷启动、集成、分阶段。

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 15:23:55–15:28:21 · I12i 补录 | I12f 原顺序，媒体模块与选择器分别在脚本第 64、67 秒启用。UID 1000 客户端 2727，媒体 UID 10097、PID 2743，选择器 2760 | 85 秒到桌面，238、241 秒复查，截图间隔 152.72 秒。MIME 精确匹配，探针与桌面退出 0。37 次启动匹配 36 个绑定，仅 shell 1690 未绑定 | 主峰值 485 个任务、1056964608 字节，查询前后及最终内存 max 均为 664。辅助峰值 6 个任务、12771328 字节。已回收，累计 90、80、37 |
| 15:31:11–15:35:39 · I12j 补录 | I12f 原顺序，媒体模块与选择器分别在脚本第 66、68 秒启用。UID 1000 客户端 2714，媒体 UID 10092、PID 2730，选择器 2747 | 85 秒到桌面，237、238 秒复查，截图间隔 150.83 秒。MIME 精确匹配，探针与桌面退出 0。36 次启动匹配 35 个绑定，仅 shell 1699 未绑定 | 主峰值 482 个任务、1056964608 字节，查询前内存 max 704，查询后及最终为 749。辅助峰值 6 个任务、7950336 字节。已回收，累计 91、81、37 |
| 15:49–15:55 · 私有候选准备 | 从 I12f 的开机脚本移出媒体模块与 Photo Picker，在 `cm17.desktop.focus=launcher` 且原五进程身份核验后按顺序启用。保留两次余量采样和启用后身份复核 | 静态检查与启动测试 8/8 通过。默认工具链缺少 clang-format，20 项绑定测试缺少 cassert。两条 SSH 路径连接超时，15:59 两轮复查均恢复 | 未启动，累计 91、81、37 |
| 16:01–16:03 · 预检与首次封装 | 预检发现原编号已占用，保留既有目录。首次封装核对原脚本时，私有脚本误要求 0755，断言失败。只读回查原镜像，属主为 0:0，模式为 0644，符合[构建脚本](../../aosp/container17/desktop/build.sh)和 [init 入口](../../aosp/container17/desktop/desktop.rc) | 原脚本摘要 `03b7247c2ac8`，由 /system/bin/sh 解释执行。将私有封装断言改为精确校验 0644 | 两个未启动的暂存容器均已删除，累计 91、81、37 |
| 16:03:16–16:03:35 · I12k 封装 | 在 I12f 上仅替换 /system/etc/cm17/boot.sh，摘要 `4620756546a9c1e5a6978d30211e734a576515da3da80fcbe6e63e84c8906af8`。按直接父镜像 I12f 校验增量，按新目录及镜像重新核对启动器和探针摘要 | 镜像 `sha256:11ec8b988f7472dd86438ae56d08188cbb4e6ff3b87041bb33a9876d0e4bf40e`。文件内容、属主、模式、单层增量和配置对照通过。启动器及完整 MIME 探针除目录和镜像 ID 外与 I12h 一致 | 暂存容器已删除，累计 91、81、37 |
| 16:03:56–16:11:19 · I12k 延迟启用 | 新空白断网副本、只读根。主实例 1.95 核、1008 MiB、504 个任务，辅助 0.05 核、16 MiB、8 个任务。先停 12 包，常规恢复 5 包，脚本第 125、126 秒依次启用媒体模块、选择器，余下 5 包继续停用 | 启动 Android 后 147 秒到 Launcher3，299、301 秒复查。两张 720×1280 截图摘要匹配，间隔 150.806 秒。首帧后 17 秒、423 个任务时执行查询。唯一结果 `Result: vnd.android.cursor.dir/image`，命令、探针与桌面均退出 0 | 主峰值 489 个任务、1056964608 字节，内存 max 1260，**零限额未通过**。辅助峰值 6 个任务、7794688 字节，事件为 0。两实例均已回收，累计 **92、82、37** |

**桌面和服务**　I12k 在延迟启用前后复核原始 PID 和启动时刻，双 Zygote 628/807、SystemServer 866、SystemUI 1427、Launcher3 1570 均保持。三次健康检查均确认用户 0 已解锁及 QuickstepLauncher 前台，最终焦点为 home。阶段 1000、Keystore 派生通知允许、四项 Framework 服务归属、第四个网络回调及首末 INetd 存活均通过。首末系统 UID 快照中 netd 与 dnsresolver 同属原 PID 529。

**查询与绑定**　只以 UID 1000 请求用户 0 的 `content://media/internal/images/media` 集合类型。I12k 客户端 3183 的包查询及 activity 审计匹配。独立媒体 UID 10084、PID 3199 为单一系统包，DE 目录校验通过，activity 和 permission_checker 查询均获准。下载进程 1849、媒体模块 3199 和选择器 3216 均已绑定。38 次启动匹配 37 个绑定，仅 shell 2038 未绑定，仍有原生 capset 错误。Java FATAL、权限检查器查找失败和相应空引用均为 0。未查询条目或读取媒体文件。

**内存事件时序**　按 NAS 的时间对照开机标记与主 cgroup 的累计采样。时间为观察时刻，无法据此将增量归因到某一个进程。

| 北京时间 | 采样时的状态 | memory.events max |
|---|---|---:|
| 16:07:14 | 已记录双 Zygote 和 SystemServer | 0 |
| 16:07:29 | 首次采到非零值，尚未记录 SystemUI 和 Launcher3 身份 | 1 |
| 16:07:56 | 12 包已停用，常规恢复尚未开始 | 1165 |
| 16:08:17 | 联系人已启用，两个延迟包均未启用 | 1197 |
| 16:08:26、16:08:27 | 媒体模块、选择器分别启用 | 1197 |
| 16:08:32 | 首帧之前 | 1260 |
| 16:08:55–16:08:57 及结束时 | 查询前、查询后与最终读数一致 | 1260 |

**结论与恢复**　I12k 延迟启用两包仍未消除早期内存限额事件，需在原配额下定位 SystemServer 启动后至首批包恢复前的内存构成。三轮冷启动均通过桌面和集合 MIME，主辅任务限额、OOM、OOM kill 和组 kill 均为 0。I12j 查询窗口内累计值增加 45，不能将 I12k 的观察推广至所有查询。I12k 的主辅启动相隔 130.2 秒，原 Docker 事件观察器在回收前到时，另用同一运行标签补采两容器退出和销毁事件。一个补采监听达到 250 秒上限退出 124，另一有截止时间的监听退出 0，两份记录中四条事件的时间戳逐条一致。三轮均已核实容器、卷、BinderFS、两个私有 cgroup、FIFO 和运行单元无残留。未改宿主权限、网络或跟踪的开机脚本。M1-03 仍未通过。Issue #8 开放，看板 In Progress，无开放 PR，未修改远端状态。

**主机复核**　加载已有 LLVM 和 JDK 环境，指定同版网络管理源码。锁定清单通过，启动及绑定测试 28/28 通过，覆盖工作区代码。lint 通过，Python 314 项中 311 通过，缺少私有库和 EGL 输入跳过 3 项。Debug 与 sanitizers CTest 各 2/2。未覆盖独立会话测试与审查。

## 2026-12-28 · Issue #8 启动早期内存构成采样

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 16:25:17–16:32:44 · I12l 阶段采样 | 复用 I12k 的镜像 `sha256:11ec8b988f7472dd86438ae56d08188cbb4e6ff3b87041bb33a9876d0e4bf40e`、原开机脚本和现有配额。主 cgroup 每轮采样后等待 50 ms，读取 `memory.current`、`memory.events`、`memory.stat`、内存 PSI 和任务数，事件计数或阶段变化时另取进程快照 | Android 主运行器退出 0。180 秒到 Launcher3，336、338 秒复拍，截图间隔 150.960 秒，五进程桌面检查和资源回收通过。主峰值 496 个任务、1056964608 字节，`memory.events max=9309`，OOM、OOM kill 和组 kill 为 0。自定义 MIME 探针因包装目录遗漏 `image.id` 在启动前退出 1，未将该轮计入 MIME 验收 | 只读构成结果见下。该轮不改变候选镜像和配额，累计完整冷启动 93 次、集成 83 次、分阶段 37 轮 |

**I12l 内存构成**　采样器从主 cgroup 读取总量，递归枚举子组中的进程。SystemServer 身份记录时 `memory.current` 为约 871.734 MiB，`anon` 约 276.398 MiB、`file` 约 564.965 MiB、其中 `shmem` 约 54.930 MiB、`kernel` 约 27.293 MiB，`memory.events max=0`。首次采到非零 `max` 前一行已升至约 1004.688 MiB，`anon` 307.859 MiB、`file` 664.191 MiB、`shmem` 56.035 MiB、`kernel` 28.289 MiB。下一采样行达到约 1007.953 MiB，`max` 首次为 6。

**I12l 增量更正**　按原始字节复算。原记录的总增量 132.953 MiB、`file` 增量 99.227 MiB 和 `anon` 增量 31.461 MiB 对应最后一行 `max=0`。再过约 51 ms，首次采到 `max=6`，此时 `file` 为 667.590 MiB、`anon` 为 307.918 MiB。从 SystemServer 标记到该行共约 2.878 秒，`memory.current` 增加 136.219 MiB，`file` 增加 102.625 MiB，`anon` 增加 31.520 MiB，`shmem` 增加 1.148 MiB，`kernel` 增加 1.000 MiB。`file_mapped` 同期净增 19.641 MiB，各计数器非原子读取。首次事件发生在 SystemServer 标记之后、SystemUI 标记和首个恢复包标记之前，媒体模块和 Photo Picker 尚未启用。按 cgroup v2 定义，`file` 包含文件系统缓存、tmpfs 和共享内存，`shmem` 是其中的 swap-backed 子类，因此 `file` 与 `shmem` 不能相加作为独立总量。[memory.stat](https://docs.kernel.org/admin-guide/cgroup-v2.html) 中的 `kernel` 还包括内核栈、页表、per-cpu、vmalloc、slab 和其他内核用量。

这轮把问题范围收窄到 SystemServer 启动后的早期文件页和匿名页增长。6,481 行 cgroup 采样对应 633 份进程快照，NAS SSH 用户读取的 `smaps_rollup` 均无有效字段，不能据此把 cgroup 增量归因到单个进程。下一步保留现有配额，在容器内 root 读取目标进程的 `smaps_rollup`，优先核对 SystemServer、双 Zygote、SystemUI 和 Launcher3 在首次 `max` 事件前后的 PSS 分类。

### I12m 进程采样与限额时序

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 18:51–18:54 · 主机与 NAS 预检 | 复算 I12l，核对缺失的镜像标识和空进程快照。私有解析器验证完整、缺字段、读取失败和启动时刻改变四种输入 | 确认 I12l 探针第 6 行在调用前失败。进程解析器只接纳完整且身份有效的记录，原镜像和恢复检查通过 | 无新增启动，累计 93、83、37 |
| 18:54:45–18:59:41 · I12m | I12k 镜像，新空白断网目录，原只读根与配额。主 cgroup 5,011 行，容器内核对原五进程 | 102 秒到 Launcher3，254、255 秒复查，两张 720×1280 截图间隔 150.839 秒且摘要匹配。UID 1000 仅返回 `Result: vnd.android.cursor.dir/image`，命令、探针和桌面均退出 0。主峰值 482 个任务、1056964608 字节，内存 max 在查询前后和最终均为 933，零限额失败。辅助峰值 6 个任务、13398016 字节，事件为 0 | 主辅任务限额、OOM、OOM kill 和组 kill 均为 0。两个容器的启动、退出、销毁均有记录，容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元已回收。累计 94、84、37 |

**I12m 服务和绑定**　双 Zygote 515/653、原 SystemServer 763、SystemUI 3495、Launcher3 3708 身份保持。阶段 1000、用户 0 解锁、派生允许、四项服务归属、第四次网络回调及首末网络存活通过。首末系统 UID 快照中 netd 与 dnsresolver 同属 PID 407。客户端 5630 包查询和 activity 审计匹配，媒体 UID 10083、PID 5646 获准查询 activity 和 permission_checker。下载 4322、独立媒体 5646 和选择器 5663 均绑定。37 次启动匹配 36 个绑定，仅 shell 4520 未绑定，仍有原生 capset 错误。Java FATAL、权限检查器查找失败及对应空引用为 0。

沿用 I12k 候选和原配额。启动前复制并校验 `image.id`，对比 I12k 的集合 MIME 探针，除目录外内容相同。将 Docker 事件监听上限从 410 秒延至 740 秒，运行器和桌面验收条件保持不变。用主 cgroup 约 50 ms 一次的采样对齐开机标记和限额，进程读取在容器内以 UID 0 执行，逐个核对 PID 与启动时刻。时刻均为观察值，各计数器和进程非同时读取。

| 相对首次非零行的时间 | 标记 | 任务 | 总量 MiB | anon MiB | file MiB | file_mapped MiB | kernel MiB | max |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| −19.461 秒 | SystemServer | 109 | 650.672 | 284.625 | 333.312 | 137.488 | 29.734 | 0 |
| −1.204 秒 | SystemUI | 315 | 894.012 | 397.406 | 443.152 | 166.164 | 48.156 | 0 |
| −0.151 秒 | Launcher3 | 409 | 996.387 | 487.344 | 443.867 | 167.980 | 59.750 | 0 |
| −0.050 秒 | 最后零值 | 416 | 1005.301 | 496.227 | 443.910 | 167.984 | 59.727 | 0 |
| 0 秒 | 首次非零 | 425 | 1006.027 | 498.930 | 443.023 | 168.441 | 58.734 | 5 |
| +21.825 秒 | 首个常规包恢复标记 | 452 | 1007.895 | 589.883 | 346.406 | 149.391 | 58.484 | 783 |

从 SystemServer 标记到首次非零，`memory.current` 增加 355.355 MiB，`anon` 增加 214.305 MiB，`file` 增加 109.711 MiB。最后约 1.204 秒内，匿名页增加 101.523 MiB，文件页净减 0.129 MiB。I12l 在 SystemServer 标记时已占 871.734 MiB，比 I12m 高 221.062 MiB，首次非零早于 SystemUI。两轮都在常规恢复前触限，但起始占用、阶段和主要增量不同。

**进程采样边界**　56 组共 169 份 `smaps_rollup` 均有完整 PSS 分类，分项和与总量相差 0–2 KiB。另有 150 份进程 I/O 字段缺失，标准错误记录 150 次读取被拒，未采用进程 I/O 数据。每组读取耗时中位数 293 ms，最长 1.798 秒。读取队列繁忙时未单独执行首次限额请求。最后一组全程零事件的窗口为 −1.588 至 −0.780 秒，随后一组跨越首次非零，计数从 0 到 45。首次完整五进程窗口为 +1.900 至 +2.387 秒，计数保持 183。下表列出各窗口的匿名页和文件页 PSS，单位为 MiB。空白表示尚未纳入该组。

| 进程 | SystemServer 标记后首组，匿名 / 文件 | 最后全零组，匿名 / 文件 | 首次五进程组，匿名 / 文件 |
|---|---:|---:|---:|
| SystemServer | 56.666 / 21.286 | 103.061 / 58.549 | 117.321 / 56.955 |
| Zygote64 | 27.064 / 76.222 | 13.565 / 42.972 | 9.954 / 37.240 |
| Zygote32 | 26.891 / 68.449 | 39.840 / 79.494 | 37.445 / 75.677 |
| SystemUI | | | 54.837 / 50.759 |
| Launcher3 | | | 42.320 / 34.119 |

在前两组相同身份的三个进程中，SystemServer 的 PSS 净增最多，约 83.873 MiB，其中匿名页 46.395 MiB、文件页 37.263 MiB。同期 Zygote32 增加 24.060 MiB，Zygote64 减少 47.127 MiB。PSS 按共享比例分摊，cgroup 另有文件缓存、内核用量和其他进程。SystemUI 和 Launcher3 缺少触限前的 PSS，不能把二者事后读数当作新增量。下一轮缩短单组读取时间，用较新的进程身份替换排队中的旧请求。

### I12n 批量读取与启动阶段对照

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 18:57–19:00 · 主机解析对照 | 完整双进程输入及缺失、重复、错序、缺项、分项和异常、身份改变和命令失败反例 | 1 个正例及 7 个拒绝用例通过。I12m 结束后核对回收及新目录 | 来自主机的解析检查无新增启动，累计 94、84、37 |
| 19:00:20–19:04:39 · I12n | 同一候选，新空白断网副本。保留原启动器、精确 MIME 探针和配额，批量采集进程 PSS，主 cgroup 4,831 行 | 82 秒到桌面，243、244 秒复查，720×1280 复拍间隔 150.855 秒，摘要匹配。命令、探针与桌面退出 0，结果仅为 `Result: vnd.android.cursor.dir/image`。主峰值 488 个任务、1056964608 字节，内存 max 187。辅助峰值 6 个任务、8359936 字节，无事件 | 主辅任务限额、OOM、OOM kill 和组 kill 均为 0，零内存限额未通过。首次等待运行单元结束达到本地轮询时限，续查同一实例，无重启。容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元已回收。累计 95、85、37 |

**I12n 服务和绑定**　原双 Zygote 472/557、SystemServer 595、SystemUI 1113、Launcher3 1248 保持。阶段 1000、解锁、派生允许、四项服务归属、第四个网络回调和首末存活均通过，首末系统 UID 快照中 netd 与 dnsresolver 同属 PID 373。UID 1000 客户端 2910 及独立媒体 UID 10097、PID 2926 服务审计通过。下载 1575、独立媒体 2926 和选择器 2942 均绑定。36 次启动匹配 35 个绑定，仅 shell 1764 未绑定，仍见 capset 错误。Java FATAL 及权限检查器异常均为 0。

保持 I12k 镜像和配额，改为每组在容器内批量读取 `stat`、`smaps_rollup`、`stat`，首尾 PID 和启动时刻必须一致。移除 I/O 读取，排队时保留较新的身份集合。184 组共 762 份有效 PSS，无读取报错。单组耗时中位数 25.3 ms，最长 183.5 ms。两次因任务数达到 470 跳过。首组五进程读取开始于 Launcher3 身份标记后约 39 ms。进程采样在首个常规恢复标记处结束，最后一组结束于首次非零前 6.700 秒。cgroup 采样持续到实例结束。

| I12n 标记 | 距首次非零 | 任务 | 总量 MiB | anon MiB | file MiB | shmem MiB | max |
|---|---:|---:|---:|---:|---:|---:|---:|
| SystemServer | −42.448 秒 | 109 | 475.773 | 285.422 | 161.770 | 54.930 | 0 |
| SystemUI | −29.355 秒 | 301 | 641.051 | 402.457 | 190.316 | 62.051 | 0 |
| Launcher3 | −27.901 秒 | 421 | 776.738 | 519.820 | 194.488 | 65.859 | 0 |
| 停包完成 | −26.396 秒 | 422 | 843.145 | 576.633 | 195.758 | 66.531 | 0 |
| DocumentsUI 恢复 | −6.574 秒 | 436 | 933.184 | 624.656 | 225.070 | 93.676 | 0 |
| 联系人恢复 | −0.251 秒 | 463 | 991.414 | 674.230 | 235.762 | 104.363 | 0 |
| 首次非零 | 0 秒 | 483 | 1006.094 | 687.738 | 236.734 | 105.559 | 1 |

**阶段增量**　取对应身份标记之后的首组 PSS。SystemServer 到 SystemUI 标记之间，cgroup 匿名页增加 117.035 MiB，SystemServer 匿名 PSS 增加 59.636 MiB。随后约 1.455 秒到 Launcher3 标记，cgroup 匿名页增加 117.363 MiB，SystemUI 匿名 PSS 增加 64.630 MiB。再过约 1.505 秒到停包完成，cgroup 匿名页增加 56.812 MiB，Launcher3 匿名 PSS 增加 46.076 MiB。从停包完成到恢复前最后一组，SystemUI 匿名 PSS 由 87.491 增至 166.193 MiB。不同进程启动、退出和共享页重新分摊均可能改变 PSS，以上为窗口内净变化。

**跨轮对照**　SystemServer 标记时，I12m 和 I12n 均为 109 个任务，匿名页分别为 284.625、285.422 MiB，shmem 均为 54.930 MiB。总量相差 174.898 MiB，文件页相差 171.543 MiB。同阶段首组双 Zygote 和 SystemServer 的文件 PSS 合计分别为 165.957、162.398 MiB，仅相差 3.559 MiB。三进程的文件 PSS 变化解释不了两轮文件页计费差异。未控制宿主页缓存状态，不能据此判定差异来源或将限额次数变化归功于采样器。

**I12n 事件窗口**　从首包恢复到首次非零共 6.574 秒，匿名页净增 63.082 MiB。首次非零在联系人恢复标记后约 0.251 秒、延迟媒体包启用前约 7.326 秒。19:02:24.176 至 19:02:24.477，查询窗口内主 cgroup 的内存 max 从 14 升至 187，之后不再增加。没有同期进程读数，不能将 173 次增量全部归于 MIME 调用。

### I12o 延长到常规包恢复

| 北京时间与任务 | 输入与操作 | 结果与证据 | 恢复与累计 |
|---|---|---|---|
| 19:03–19:05 · 主机与启动前检查 | 延长观察窗口，复跑批量读取正例和七个反例。核对 I12n 回收、I12o 新目录、镜像、启动器与探针 | 8 项解析检查通过。未改变启动顺序、容器权限、任务和内存配额 | 主机检查无新增启动，累计 95、85、37 |
| 19:05:26–19:10:28 · I12o | I12k 原镜像，新的空白断网副本。主 cgroup 5,380 行，225 组共 943 份有效 PSS。每组中位 25.631 ms，最长 190.948 ms | 120 秒到 Launcher3，271、273 秒复查。两张 720×1280 截图摘要匹配，间隔 150.798 秒。UID 1000 集合查询唯一结果 `Result: vnd.android.cursor.dir/image`。命令、探针与桌面均退出 0。主峰值 501 个任务、1029476352 字节，辅助峰值 7 个任务、7946240 字节。两组任务限额、内存限额、OOM、OOM kill 和组 kill 全为 0 | 主辅启动、退出、销毁逐项匹配。容器、卷、BinderFS、两个 cgroup、FIFO 和运行单元均已回收。累计完整冷启动 **96** 次、集成 **86** 次、分阶段 **37** 轮 |

**同轮结果**　原双 Zygote 481/572、SystemServer 607、SystemUI 1160、Launcher3 1280 身份保持。三次均核对用户 0 解锁与 QuickstepLauncher 前台，末次焦点为 home。阶段 1000、派生允许、四项 Framework 服务归属、网络回调 4 和首末网络存活通过。首末系统 UID 快照中 netd 与 dnsresolver 同属 PID 382。客户端 3114 的包查询和 activity 审计匹配，单一媒体包 UID 10100、PID 3130 的 DE 目录及 activity、permission_checker 查询均通过。下载 1609、独立媒体 3130 与选择器 3147 已绑定。39 次启动匹配 38 个绑定，仅 shell 1808 未绑定，仍有原生 capset 错误。Java FATAL 和权限检查器异常为 0。M1-03 保持未勾选。

在同一 I12k 镜像和配额下延长采样，直到首个延迟包启用，或首次限额与首个恢复标记均出现 3 秒后结束。主 cgroup 的采样持续到实例退出。仍在任务数达到 470 时跳过进程读取。保留 I12n 的批量读取、启动时刻复核、PSS 分类检查、原始 MIME 结果和服务审计要求。

**同一阶段的匿名页差异**　以首个常规恢复标记 DocumentsUI 为零点。I12n、I12o 在约 −150 至 −126 ms 都有一组原五进程测量。下表中的主 cgroup 数据取自每组读取开始前，进程数据为该组匿名 PSS，单位为 MiB。

| 测量项 | I12n | I12o | I12n 减 I12o |
|---|---:|---:|---:|
| 主 cgroup 匿名页 | 624.215 | 522.215 | 102.000 |
| 主 cgroup 文件页 | 225.070 | 359.570 | −134.500 |
| SystemUI 匿名 PSS | 166.193 | 117.133 | 49.061 |
| Launcher3 匿名 PSS | 79.443 | 43.935 | 35.509 |
| SystemServer 匿名 PSS | 136.036 | 132.250 | 3.786 |
| Zygote32 匿名 PSS | 44.430 | 43.539 | 0.891 |
| Zygote64 匿名 PSS | 9.544 | 8.066 | 1.478 |

各差值先用原始数值计算，再取三位小数。SystemUI 与 Launcher3 的匿名 PSS 合计相差 84.569 MiB，是这组进程中最大的两项差异。I12o 在 SystemServer 标记时的匿名页已比 I12n 少 57.660 MiB，且首包前的文件页更多。不能直接将 84.569 MiB 视为 cgroup 节省量，也不能把限额变化归因于单一应用或采样方式。

**恢复过程**　I12o 在脚本第 60、72、73、74、85 秒恢复五个常规包，第 107、108 秒启用两个延迟包。联系人标记后首组的 SystemServer、SystemUI 和 Launcher3 匿名 PSS 分别为 138.344、113.665、45.015 MiB。媒体包标记前末组分别为 139.117、114.056、45.422 MiB。部分高任务数窗口仅有 cgroup 观测。I12n 和 I12o 在采到的五进程记录中 `SwapPss` 均为 0，I12o 的主 cgroup 在 19:07:49 与 19:08:28 读取的 `memory.swap.peak` 均为 0。未对宿主缓存或回收参数做干预。

**观察边界**　I12o 在首包恢复标记后约 0.602 秒采到 981.785 MiB，与最终主峰值一致，距上限 26.215 MiB。查询前后及最终均为零事件。按任务余量跳过 208 次读取，连续两组之间的最长空档为 18.634 秒。初次只读汇总假设一定存在非零行，出现 `StopIteration`，已改为单列全零情况，复核主报告及 5,380 行采样，无重启。I12m、I12n、I12o 的主内存 max 依次为 933、187、0，只有 I12o 在同一副本通过零限额与集合 MIME，未证明可稳定复现。未访问条目、媒体文件、崩溃报告正文或密码材料，未改宿主权限、配额、网络范围或跟踪的启动脚本。

**主机收尾**　加载项目 LLVM、JDK 17 和同版 r2 网络管理源码后，锁定清单与两次完整 lint 通过。每次 Python 314 项中 311 项通过、3 项因缺少私有库和 EGL 输入跳过，Debug 与 sanitizers CTest 各 2/2。仓库链接、脚本、忽略与隔离定向检查 4/4，差异检查通过。三轮各自的主报告、探针日志、容器事件和两类采样共 15 个文件的本地摘要与 NAS 一致。三轮 NAS 均未包含工作区另有的 shell 与 Zygote 候选。Issue #8 开放，看板 In Progress，无开放 PR，未改远端状态。独立会话验证和审查均未覆盖。

## 2026-12-28 · Issue #8 Shell 绑定与整机复验

**对照与边界**　沿用 [I12o](#i12o-延长到常规包恢复) 的空白断网配置和 I12k 私有启动顺序。主实例 1.95 核、1008 MiB、504 个任务，辅助 0.05 核、16 MiB、8 个任务。核对同一轮原 SystemServer 写出的所有用户 0 启动与绑定记录，按 PID、进程名和出现次数双向匹配。另查 shell 广播进程的身份、服务审计及原生错误。单独的桌面命令成功不能替代这些检查。

| 北京时间与任务 | 改动与检查 | 结果与累计 |
|---|---|---|
| 19:15–19:17 · 主机前测 | I12o 的 shell 1808 在 HeapDumpReceiver 广播启动时有两条相同的 capset EPERM 记录，对应一次原生中止。后续用新核验器回放该轮时检出 39 次启动、38 次绑定，缺 shell，无多余绑定 | 同版 r2 锁定清单通过，离线与绑定定向测试分别 28/28、20/20。缺能力位、能力存在、读取错误、错误身份与包组、服务未发布及审计失败均有对照。零新增启动，累计 96、86、37 |
| 19:17:43–19:18:31 · 增量编译 | 在私有副本从锁定源码重建旧 Zygote，逐字核对旧输入。原 AndroidRuntime、Debug 和 Zygote 对象重链后与旧运行库逐字节相同。仅重编 Zygote 对象并重链，另用工作区输入重建服务管理器 | 运行库 1850 个导出及依赖与 SONAME 共 106 项保持一致，服务管理器导出及依赖也一致。r2 原有 UsePerAppMemcg 弃用警告 1 条。构建单元已退出，零新增启动 |
| 19:18–19:19 · 封装与预检 | 只替换 64 位 libandroid_runtime.so 和 servicemanager。读回两份文件的内容、属主、组及模式，核对三份桌面脚本、镜像配置、直接父层与差异清单。核实新目录未占用、I12o 回收及旧输入摘要 | 封装容器未启动并已移除。保留 I12o 的采样和 MIME 探针，仅改目录和镜像标识。零新增启动 |

[Zygote](../../aosp/container17/diagnostic/build_zygote_runtime.py) 只在指定产品的可调试、空白离线副本中，对 UID、GID 均为 2000 且属于虚拟机组的进程，在确认 Docker 标识存在、SELinux 未启用且能力边界缺少 SYS_NICE 时省去该位。其余位不变。容器未增加能力。对照 I12f 的实际输入，[查询路由](../../aosp/container17/diagnostic/offline_dns.py)只新增 UID 2000 的 activity 分支，[包组策略](../../aosp/container17/diagnostic/nas/app_queries.h)将唯一系统包 com.android.shell 限于已发布的 activity。此处验证广播进程启动，不涵盖交互式 shell。

| 本轮输入或产物 | SHA-256 |
|---|---|
| I12p 的直接父镜像（I12k） | `11ec8b988f7472dd86438ae56d08188cbb4e6ff3b87041bb33a9876d0e4bf40e` |
| I12p 镜像 | `2ee9741102b5a048700467422c9b3b1709cab44f0d31858cdb9fb6b9b2fe3d0c` |
| 实际 Zygote 编译源码 | `902ef8a5915159fa630876483b95e8b57824c79d5bd7b665f96da9c3e7aef322` |
| libandroid_runtime.so | `c994c9958dddb390de8a8bf990ac8551b8d054d9df998815349cd5bf49df7cb4` |
| servicemanager | `7b5e19d312c2a8a88c1d076562c6760249bbea69341f75c0a7775987f9192bf1` |
| 私有启动脚本 boot.sh | `4620756546a9c1e5a6978d30211e734a576515da3da80fcbe6e63e84c8906af8` |
| 私有运行器 run-i10l-observed.sh | `1d6ca23d822185b54e69d75fbf4ab4a89397d6d0e8eec5a33573d7520a726624` |

本轮构建脚本输入包括 `build_zygote_runtime.py`（`5e5756f4c7e9`）、`offline_dns.py`（`2e8424080252`）、`nas/app_queries.h`（`2ec61517aac2`）。本轮私有包装脚本 run.sh、probe.sh 和 sample.py 的 SHA-256 前缀分别为 `e4a6bc33bf10`、`cd273b8bb391`、`4966965c6630`。完整校验清单与原始记录留在私有工作区。

### I12p 同轮验收

| 北京时间与任务 | 实测 | 恢复与累计 |
|---|---|---|
| 19:19:21–19:23:41 · I12p | 私有运行器 `bash ./run-i10l-observed.sh "$image" --check`，并行记录服务、容器事件、内存与集合 MIME。93 秒到桌面，245、246 秒复查。三次任务数 446、422、422。38 次启动全部匹配绑定，精确 MIME、桌面与探针均通过 | 主辅容器、临时卷、BinderFS、两个 cgroup、FIFO、临时配置和运行单元均已回收。累计完整冷启动 **97** 次、集成 **87** 次、分阶段 **37** 轮 |
| 19:23–19:24 · 只读复核 | 主机汇总最初按字符串比较带前导空格的行数，随后从错误的子目录运行复核脚本，出现 FileNotFoundError。改用数值比较并在本轮目录复核。运行报告、探针、生命周期及两类采样共五份文件的摘要均与 NAS 一致 | 仅重做只读核验，无新增启动。4,892 行 cgroup 记录，253 组共 1,118 份有效 PSS，任务余量不足时跳过 51 次进程读取 |

**Shell 和应用绑定**　原 SystemServer 543 在 19:20:10.187 记录 shell 广播启动，UID 2000、PID 1712 在 .211 完成绑定，.235 有 HeapDumpReceiver 执行记录，.236 由 ActivityManager 以 `empty #1` 回收。未见原先的启动超时。单一系统包的 activity 查询获准一次，activity_task、netstats 和 content_capture 仍被拒。主辅能力边界均无 SYS_NICE。capset 报错、JNI FatalError、Java FATAL、应用崩溃事件、attach 空引用、权限检查器异常与 ANR 均为 0。

I12o 和 I12p 的启动进程名集合相同，均有 31 个不同名称。PermissionController 启动次数由 7 变 5，DeviceLockController 由 2 变 3，其余次数相同。I12p 共 38 次启动、38 次绑定，双向核对均无遗漏或多余记录。下载进程 1494、独立媒体模块 3038、相册选择器 3055 均已绑定。此处统计启动事件，不能将 38 解释为全部安装包数量。

**桌面与服务**　双 Zygote、SystemServer、SystemUI、Launcher3 的原始 PID 与启动时钟分别为 `440:173659963`、`510:173660244`、`543:173660500`、`1055:173661746`、`1193:173661848`。三次核验身份、用户 0 解锁和 QuickstepLauncher 前台通过。开机完成属性为 1，动画已停止，末次焦点 home。两张 720×1280 截图各自摘要与报告一致，间隔 150.807 秒。阶段 1000、Keystore 派生通知允许通过。activity、network_management、netstats 和 connectivity 归原 SystemServer，早期及首末网络存活通过。首末系统 UID 快照中 netd 与 dnsresolver 同属 PID 340，网络栈 1098 登记第 4 个回调。root 的 dnsresolver 查询仍被拒，归属依据为系统 UID 快照。

**媒体与资源**　先停 12 包，脚本第 50、51、52、54、62 秒恢复五包，第 74、75 秒启用媒体和选择器，仍停五包。首帧后 17 秒、424 个任务时，UID 1000 客户端 2999 只查用户 0 的 `content://media/internal/images/media` 集合类型，唯一结果为 `Result: vnd.android.cursor.dir/image`。客户端包查询与 activity、单一媒体包 UID 10098 的 DE 目录及 activity、permission_checker 审计匹配。未查媒体条目，未读取报告正文或密码材料。

| 实例 | 任务峰值 | 内存峰值（字节） | 任务 max | 内存 low / high / max | OOM / OOM kill / 组 kill |
|---|---:|---:|---:|---|---|
| 主 | 482 / 504 | 821821440 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 辅助 | 6 / 8 | 7553024 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |

**事件口径**　主辅各有一次启动、退出和销毁。末次网络快照后，运行器按既定顺序用 `docker rm -fv` 回收主辅容器，各产生一次信号 9 和退出码 137。两组 OOM kill 计数为 0。应用空进程回收、容器清理信号和 OOM kill 分开统计。

**范围**　I12p 在该 NAS 的裁剪配置下单次通过 M1-03。I12o 和 I12p 都有 WebViewUpdateServiceImpl2、QuickstepModelDelegate、PulledMetrics 各一条非致命空引用，I12p 仍有 SystemUI 查询 tethering 被拒 1,079 次。另有 35 次 netstats 查询被拒，网络栈 UID 1073 对 netstats、netd 和 dnsresolver 的查询均获准。此次未触发 DropBox 排队故障。I10v 的排队写入及 I11j 的普通写入见[历史证据及限制](../../aosp/container17/diagnostic/nas/README.md#报告后台执行的证据)。工作区的桌面脚本使用原恢复顺序，I12p 只验证上列私有脚本。未验证重复稳定性、正式控制台或完整应用集。

**主机**　`build/venv/bin/python tools/check.py --lint` 通过，Python 314 项中 311 项通过，原始库差分、展开表与 EGL 完整构建因缺少私有输入跳过。Debug 与 sanitizers CTest 各 2/2。未运行独立会话测试、独立审查或远端 CI。 复核时 Issue #8 开放，看板 In Progress，无开放 PR，未改变远端状态。

## 2026-12-28 · Issue #8 仓库启动顺序与镜像复核

### I12q 启动顺序复验

**输入与判据**　沿用 [I12p](#i12p-同轮验收) 的 NAS、裁剪配置、离线运行器和集合 MIME 探针。主实例 1.95 核、1008 MiB、504 个任务，辅助 0.05 核、16 MiB、8 个任务。使用新的运行目录和空白 tmpfs。要求每轮由原 SystemServer 记录的用户 0 启动与绑定按 PID、进程名、次数双向匹配，另验 shell 广播、媒体、服务、解锁、桌面复拍、主辅资源与回收。启动次数随调度变化。

| 北京时间与任务 | 操作与实测 | 次数及恢复 |
|---|---|---|
| 19:30–19:33 · 主机前测与修复 | 旧 [boot.sh](../../aosp/container17/desktop/boot.sh) 摘要前缀 `03b7247c2ac8`，旧测试 8/8 通过。新增前台超时反例时旧脚本已启用 7 包，预期 5 包。同步 I12p 顺序后，模拟回读错误的返回值被后续判断覆盖，改为显式返回失败。[启动](../../aosp/test_nas_boot.py)与[唤醒](../../aosp/test_nas_welcome.py)共 29 项通过 | 仅主机模拟，新增启动 0 次，累计 97、87、37 |
| 19:33 · NAS 预检与读回 | 核对 I12p 回收、原任务根、镜像层、配置、容量和运行器摘要。创建未启动的断网只读容器，从镜像读回下表四个脚本。内容均与工作区相同，属主和组均为 0，模式 0644 | 读回容器已移除。运行目录已更换，包装、探针及采样脚本只改轮次标识，未重编或重封装镜像。新增启动 0 次 |

| 本轮复用镜像及镜像内脚本 | SHA-256 |
|---|---|
| I12p 镜像 | `2ee9741102b5a048700467422c9b3b1709cab44f0d31858cdb9fb6b9b2fe3d0c` |
| boot.sh | `4620756546a9c1e5a6978d30211e734a576515da3da80fcbe6e63e84c8906af8` |
| welcome.sh | `28059af37938422fa918f1f95221957340e82cdeb2f38cdd92d9dfb1afad0e12` |
| health.sh | `11c0bb326b957283f73af303751b526fe3f6d511402106e4fd62dcf3f5a43df9` |
| live.sh | `6e987f7a7eddc43b472752b45d8e8a0de324886a729bf413457b8dfb51fd0181` |

私有运行器 `run-i10l-observed.sh` 与 I12p 相同。I12q 的 run.sh、probe.sh、sample.py 摘要前缀依次为 `051a20bafd60`、`5c5860f65a73`、`029e105071e2`。未直接运行仓库的宿主入口 `desktop/run.sh`。

| 北京时间与任务 | 操作与实测 | 次数及恢复 |
|---|---|---|
| 19:33:41–19:38:11 · I12q | `bash ./run-i10l-observed.sh "$image" --check`。第 102 秒到 Launcher3，第 254、255 秒复查，任务数 447、425、425。两张 720×1280 截图分别与运行报告摘要一致，间隔 150.839 秒。启动与绑定 37/37，桌面和探针均退出 0 | 主辅容器、临时卷、BinderFS、两个 cgroup、FIFO、临时配置和运行单元均已回收。累计完整冷启动 **98** 次、集成 **88** 次、分阶段 **37** 轮 |
| 19:34–19:37 · 并行主机检查 | 锁定清单通过。加载 LLVM、JDK 17 和锁定的 r2 网络管理源码后，`build/venv/bin/python tools/check.py --lint` 通过。Python 315 项中 312 项通过，含 11 项 r2 JVM 差分。原库差分、展开表与 EGL 构建缺私有输入跳过。Debug 和 sanitizers CTest 各 2/2 | 在主机临时副本回放旧顺序，分别删除第二批前的身份复核、启用前余量复查、末包后等待或第二批独立时限，五种反例均检出。零新增启动 |
| 19:38 · 只读复核 | 主报告、探针、容器事件、cgroup 和进程采样五份文件的本机与 NAS 摘要一致。5,059 行 cgroup 记录，253 组共 1,107 份有效 PSS，任务余量不足跳过 55 次进程读取 | 核对 I12p 与 I12q 使用同一镜像、不同运行目录及容器。零新增启动 |

**恢复与绑定**　开机完成前停用 12 包。按 boot.sh 计时，第 55、56、57、58、66 秒依次恢复 documentsui、managedprovisioning、providers.calendar、settings、providers.contacts，第 79、91 秒启用媒体和相册选择器。其余 5 包保持停用。延迟启用等的是系统用户确认 Launcher3 为前台应用，最终桌面窗口焦点在唤醒后另验。两轮启动进程名集合相同，共 31 个名称。仅 DeviceLockController 从 3 次变成 2 次，故本轮 37 次启动，比 I12p 少 1 次。两轮均无缺失或多余绑定。

shell 广播进程 1755 获准查询 activity，完成绑定并执行 HeapDumpReceiver，随后以 `empty #1` 回收。activity_task、netstats、content_capture 仍被拒，主辅均无 SYS_NICE。未见 capset 报错、进程启动超时、attach 空引用、Java FATAL、JNI FatalError、应用崩溃事件或 ANR。下载进程 1561、媒体模块 3093、选择器 3110 均已绑定。首帧后第 18 秒、427 个任务时，UID 1000 客户端 3077 仅查询用户 0 的 `content://media/internal/images/media` 集合类型，唯一结果为 `Result: vnd.android.cursor.dir/image`。客户端包组及 activity、媒体包 UID 10102 的 DE 目录及 activity、permission_checker 审计通过。

**桌面与服务**　zygote、zygote64、SystemServer、SystemUI、Launcher3 的 PID 和启动时钟分别为 `469:173746319`、`546:173746702`、`578:173746984`、`1103:173748318`、`1228:173748423`。三次原身份、用户 0 解锁与 QuickstepLauncher 前台通过。阶段 1000 完成，开机属性和动画退出标志均为 1，动画 stopped，最终焦点 home。原 SystemServer 的 Keystore 通知先拒绝后允许，仅核对布尔结果。activity、network_management、netstats、connectivity 归 578。系统 UID 首末均确认 netd 和 dnsresolver 归 370，启动时钟 173746227，网络栈 1154 登记第 4 个回调。早期与首末网络存活通过。

| 实例 | 任务峰值 | 内存峰值（字节） | 任务 max | 内存 low / high / max | OOM / OOM kill / 组 kill |
|---|---:|---:|---:|---|---|
| 主 | 487 / 504 | 804888576 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 辅助 | 6 / 8 | 7487488 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |

**边界**　主辅在末次复拍后各有一次清理信号 9、退出码 137 与销毁，未出现 OOM 事件。仍有 WebViewUpdateServiceImpl2、QuickstepModelDelegate、PulledMetrics 各一次非致命空引用。SystemUI 查询 tethering 被拒 1,097 次，另有 34 次 netstats 查询被拒，网络栈 UID 1073 对 netstats、netd、dnsresolver 查询均获准。未触发 DropBox 排队故障，未读取报告正文、媒体条目或密码材料。两轮仅覆盖同一 NAS 的裁剪镜像，未验完整应用集、正式控制台、M1-11 全部条件、独立测试、代码审查或远端 CI。Issue #8 开放，看板 In Progress，无开放 PR。

**文档复核**　同步任务树、总览、阻塞记录和测试矩阵后，仓库链接、脚本、忽略与隔离检查 4/4，`git diff --check` 通过。

## 2026-12-28 · Issue #8 独立测试

### 启动时限与测试复核

**结论**　[I12p](#i12p-同轮验收) 与 [I12q](#i12q-启动顺序复验) 的整机结果可核实。独立主机测试发现两条越过 [60 秒总时限](../../aosp/container17/desktop/README.md#启动) 的路径，当前候选待修。对照基线 `0228f2196e2fdb6ddc9673cd973a5e7ef1237e86`，测试对象为 `e7e122c1bb17f818dc5abbafb00d3a249149dd0c` 上的未提交工作区。启动和唤醒脚本摘要前缀分别为 `4620756546a9` 和 `28059af37938`。本次未改实现及测试，尚无最终候选 SHA。

| 北京时间与检查 | 独立结果 |
|---|---|
| 19:42–19:45 · 主机回归 | 交接清单 12 项一致。锁定清单与 lint 通过，315 项 Python 中 312 项通过，原始库差分、展开表和 EGL 完整构建缺少私有输入跳过。含 11 项同版 r2 网络管理 JVM 差分。Debug 和 sanitizers CTest 各 2/2。 |
| 19:44–19:52 · NAS 只读核验 | 两轮各 5 份本地证据摘要与原目录一致。按原 SystemServer、用户、PID、名称及先后顺序配对，I12p 38/38、I12q 37/37，仅 DeviceLockController 相差一次。I12o 反例 39/38，缺 shell。复核原五进程、阶段 1000、解锁与 Keystore 布尔结果、服务归属、网络回调和首末存活、shell 广播、精确集合 MIME 及审计。四张 PNG 通过摘要、像素与尺寸检查，间隔 150.807 和 150.839 秒。 |
| 19:46–19:52 · 定向与原生对照 | 相对基线变动的 11 个测试文件共 123/123，另启用的 I10a 包表计入其中，与 lint 重叠。I12p、I12q 各用 133 行空白包表与模拟目录检查 5 组身份、12 个服务、发布与未发布状态、额外成员拒绝，均通过。快捷方式 r2 JVM 首次误用 JDK 的 bin 子目录，改用 JDK 根目录后原版、候选各 12/12。 |
| 19:48–19:52 · 资源与报告 | 两轮共 9,951 行主组采样，主辅最终任务、内存限额和 OOM 各项均为零。清理信号在末次截图和网络快照后。主机另验宿主 `events()` 在内存 max 非零或缺失时仍返回 0，桌面通过标志不能单独证明零限额。历史 I10v 的排队告警、EAGAIN、异线程添加与 5,225 字节文件元数据匹配，添加后 210 ms 该线程继续工作。I11j 三次普通添加与三份文件相差至多 1 ms。I12p、I12q 未触发此回退，未读取报告正文。 |
| 19:48–19:53 · 启动与唤醒对照 | 统一虚拟时钟，保留两端真实控制流、余量循环和进程校验，模拟 Android 命令与耗时。修正模拟命令取参及测试替换锚点后，独立检查 8/10，失败见下。原有 29 项全过，6 份单独改动的临时副本中检出 2 份。 |

**阻塞复现**　以 [welcome.sh](../../aosp/container17/desktop/welcome.sh) 启动为第 0 秒。两例均在第 44 秒确认 Launcher3，任务上限 504，无任务限额事件。取值由 473 个任务降至 472 个，恰好恢复 32 个名额。

1. 第 62 秒才满足余量。唤醒脚本已在第 60 秒失败退出，[boot.sh](../../aosp/container17/desktop/boot.sh) 却在第 63、64 秒启用媒体和选择器，第 65 秒发出首次唤醒，第 120 秒才失败。应在超时后停止启包和输入。
2. 第 54 秒满足余量，第 57 秒唤醒，第 59 秒开始检查 home。立即返回时正常通过。检查耗时 2 秒时仍在第 61 秒发布 home 并通过。应在健康检查返回后复核截止时间。

**测试缺口**　[恢复测试](../../aosp/test_nas_boot.py) 在设置屏幕超时前截断，替换身份函数。[唤醒测试](../../aosp/test_nas_welcome.py) 跳过恢复等待，模拟 awk 按文件名返回启动时刻。原套件能检出取消双采样和删除启包前余量复查。把第二批窗口改成 600 秒、跳过媒体启用回读、删去设置后的首次唤醒前身份复查、将进程启动时刻错读为相邻字段，四份副本均通过原 29 项。独立用例逐项检出。修复后应在两端共享的时间线上复测，并用不同启动时刻、真实 stat 字段及各包独立回读做回归。

**范围与回收**　仅主机对照及原 NAS 隔离目录只读核验。两个运行单元均已停止，主辅容器、卷、BinderFS、cgroup、管道和临时配置均已回收。本次新增启动 0 次，累计完整冷启动 98 次、集成 88 次、分阶段 37 轮。未验证新冷启动、仓库宿主入口整机运行、从零重建、正式控制台、完整应用集、远端 CI 或最终提交。Issue #8 开放，看板 In Progress，无开放 PR。

## 2026-12-28 · Issue #8 启动时限修复与整机复验

### I12r 共享截止时间

沿用原 NAS、空白 tmpfs、断网、裁剪 12 包后恢复 7 包的配置和私有宿主运行器。主实例 1.95 核、1008 MiB、504 个任务，辅助 0.05 核、16 MiB、8 个任务。计数顺序为完整冷启动、集成启动、分阶段验证，含失败。时间为北京时间。

| 时间与任务 | 操作与实测 | 次数及回收 |
|---|---|---|
| 19:58–20:02 · 主机复现 | 与 I12q 的 12 项源码摘要一致。复现[独立测试](#启动时限与测试复核)两例。第 44 秒确认 Launcher3，第 62 秒才有余量时，旧版第 63、64 秒启包、第 65 秒唤醒。第 59 秒开始检查 home，耗时 0 秒应通过，耗时 1 或 2 秒应拒绝，旧版均通过。原 29 项只检出 6 份改动中的 2 份 | 未启动，98、88、37 |
| 19:59、20:04 · 预检与封装 | 核对父镜像、上轮回收、配额和空间。在未启动的副本只替换下面两个脚本，逐项核对差异、配置、父层及读回内容。镜像内四个桌面脚本均为 0:0、0644 | 封装和只读副本均已移除，新增启动 0 次 |
| 20:02–20:04 · 修复与主机对照 | [welcome.sh](../../aosp/container17/desktop/welcome.sh) 从 uptime 计算 60 秒截止时间，检查前后复核。[boot.sh](../../aosp/container17/desktop/boot.sh) 在 launcher 后读取同一时刻，核对恢复、输入与 home。两条反例转绿。启用真实 awk 后，旧夹具缺替换进程 stat，重复焦点还会耗尽时钟样本。补齐并区分计时场景后 34/34。第二批改 600 秒、漏媒体回读、设置后漏身份复查、相邻 stat 字段均检出 | 仅主机对照，无新增启动 |
| 20:05:22–20:06:27 · I12r | `bash ./run-i10l-observed.sh "$image" --check`。五个身份已记录，早期网络存活。12 包停用后首批恢复前触及任务上限，`cm17-desktop exit=1 phase=restore line=262`。未启包、未进入唤醒流程、未到桌面，集合探针未执行。运行器和探针退出 1、2 | 失败，累计 **99、89、37**。主辅容器、卷、BinderFS、两个 cgroup、FIFO、临时配置和运行单元均已回收 |
| 20:06–20:07 · 主机与回收核对 | 新增查询耗时、无效截止时间与有效确认跨界反例，启动与唤醒 37/37。5 份本地采样和报告摘要与 NAS 一致。主机采样 993 行，最高读数 496，未捕捉瞬时峰值。回收时容器内 PSS 读取管道中断，记录 `BrokenPipeError` | 未新增启动。下轮在 Launcher3 身份出现时结束可选 PSS 读取，保留主机采样、最终计数与所有验收条件 |

| 输入 | SHA-256 |
|---|---|
| I12p、I12q 父镜像 | `2ee9741102b5a048700467422c9b3b1709cab44f0d31858cdb9fb6b9b2fe3d0c` |
| I12r 镜像 | `d56771ed3b616daee5af26dbec7bcda8f0ba93a5d3c3e2486156ade1abcc92db` |
| boot.sh | `a5401cc05712fa96299b8f56f5353384f3dc92ecfea36632a6c12b92365b3ff9` |
| welcome.sh | `8d8013a4ea8039a6646ed07c3da4bde9b0533e389b624164c217d5d2f0eb3531` |

health.sh、live.sh 与 [I12q](#i12q-启动顺序复验) 摘要一致。I12r 主峰值 504 个任务、763723776 字节，任务限额事件 1 次，辅助 6 个任务、7479296 字节，任务限额事件 0 次。两组内存 low、high、max 及 OOM、OOM kill、组 kill 均为 0。无法由采样确定触限的具体线程。

### I12s 整机复验

与 I12r 使用同一镜像和配额，另建空白断网副本。唯一的观察方式变化是发现 Launcher3 身份后结束可选的容器内 PSS 读取，释放读取进程。主机侧 cgroup 采样贯穿运行期，仍按两组最终计数和容器事件验收。两轮差异不足以证明读取进程导致 I12r 触限。

| 北京时间与任务 | 操作与实测 | 次数及回收 |
|---|---|---|
| 20:08 · 预检与启动 | 核对上轮回收、镜像配置与父层、脚本校验表、独立目录及实际主辅配额。网络均为 none，根只读、私有 cgroup，均无 SYS_NICE。启动命令与 I12r 一致 | 新的运行单元和独立临时数据 |
| 20:08–20:11 · 并行主机验证 | 加载项目 LLVM、JDK 17 与锁定的 r2 网络管理源码。`build/venv/bin/python aosp/verify.py lock` 和 `build/venv/bin/python tools/check.py --lint` 通过。Python 323 项中 320 项通过，含 11 项 r2 JVM 差分。原始库差分、展开表与 EGL 完整构建缺私有输入跳过。Debug 与 sanitizers CTest 各 2/2 | 主机对照零新增启动 |
| 20:08、20:10 · 反例复查 | 最终脚本上分别模拟第二批重新计 600 秒、共享时限改为 600 秒、漏媒体回读、设置后跳过身份复查、错读 stat 前后相邻字段、取消双采样、漏启包前余量复查、漏健康检查后的截止判断、漏首次唤醒前的截止判断。十份临时副本均检出。按新属性和 uptime 接口适配原独立时序夹具，由实施会话回放 6 例 | 第 62 或 73 秒才有余量时两端均在 60 秒退出，没有启包或输入。第 54 秒有余量时，第 55、56 秒启包，57 秒唤醒。第 59 秒检查立即成功，耗时 1 或 2 秒均不发布 home。耗时 2 秒时启动端第 60 秒退出，检查端第 61 秒返回失败 |
| 20:08:20–20:13:01 · I12s | 第 113、265、266 秒三次桌面检查通过，任务数 456、435、435。两张 720×1280 PNG 的摘要、尺寸、校验和、透明度与像素检查通过，间隔 150.806699168 秒。桌面和集合探针均退出 0 | 累计完整冷启动 **100** 次、集成 **90** 次、分阶段 **37** 轮。两容器、卷、BinderFS、两个私有 cgroup、FIFO、临时配置及运行单元均已回收 |
| 20:13 · 只读复核 | 原始事件按 SystemServer、用户、PID、进程名及先后顺序逐条配对。复用上次独立测试的证据检查脚本，改为本轮目录和镜像，由实施会话执行。5 份报告及采样文件的本地摘要与 NAS 一致。5,298 行 cgroup 采样，74 组共 222 份有效 PSS，读取进程退出 0。未采集 Launcher3 的 PSS | 新增启动 0 次。记录与 I12r 不同的实例和目录，核实销毁在末次复拍及网络检查之后 |

**镜像与时间线**　镜像和内部脚本摘要见 [I12r](#i12r-共享截止时间)。私有 `run-i10l-observed.sh` 与 I12q 相同，I12s 包装、集合探针和采样脚本摘要前缀为 `0e06a285ce3c`、`279b4b144c78`、`f5dda642102f`。按 boot.sh 计时，第 50、63、64、65、77 秒依次启用 documentsui、managedprovisioning、providers.calendar、settings、providers.contacts，第 101、105 秒启用媒体提供者和选择器。另 5 包保持停用。按 welcome.sh 起点计算，启动端第 0.42 秒读到 launcher，上滑一次，第 13.06 秒确认 home，距两端共用的截止时间还剩 46.94 秒。整机未人为注入超时，截止边界在主机模拟验证。

**身份与服务**　zygote、zygote64、SystemServer、SystemUI、Launcher3 的 PID 与启动时刻分别为 `441:173953906`、`511:173954179`、`548:173954426`、`1056:173955682`、`1189:173955795`。三次均为原进程、用户 0 解锁与 QuickstepLauncher 前台。阶段 1000、sys.boot_completed 和 dev.bootcomplete 为 1、动画退出标志 1 和 bootanim stopped 均已核实。Keystore 通知先拒绝后允许，仅核对布尔结果。activity、network_management、netstats 和 connectivity 属于原 SystemServer 548。系统 UID 的首末快照中 netd 与 dnsresolver 同属 342，启动时刻 173953824。网络栈 1107 登记第 4 个回调，早期和首末存活通过。

**绑定与媒体**　38 次启动全部绑定，31 个进程名与 I12q 相同，permissioncontroller 多启动 1 次。shell 1682 获准查询 activity，完成广播绑定并执行 HeapDumpReceiver，随后作为空进程回收。下载进程 1489、媒体模块 2913 和选择器 2930 已绑定。UID 1000 客户端 2869 查询用户 0 的 `content://media/internal/images/media` 集合，唯一结果为 `Result: vnd.android.cursor.dir/image`。包组、目录属主、activity 及媒体模块的 permission_checker 审计通过。未读取媒体条目、密码材料或崩溃报告正文。

| 实例 | 任务峰值 | 内存峰值（字节） | 任务 max | 内存 low / high / max | OOM / OOM kill / 组 kill |
|---|---|---|---|---|---|
| 主 | 504 / 504 | 764461056 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 辅助 | 6 / 8 | 8142848 | 0 | 0 / 0 / 0 | 0 / 0 / 0 |

**限制**　主实例曾没有任务余量。I12r 与 I12s 峰值均为 504，只有 I12r 记录到一次任务限额事件。I12s 两组各有一次回收信号 9、退出码 137 和销毁，无 OOM 事件。没有 capset 错误、进程启动超时、attach 空引用、Java FATAL、JNI FatalError、崩溃事件或 ANR。仍有 WebViewUpdateServiceImpl2、QuickstepModelDelegate 和 PulledMetrics 非致命空引用各一次，tethering 查询拒绝 1,180 次，netstats 拒绝 35 次。网络栈 UID 1073 对 netstats、netd、dnsresolver 的查询获准。未触发 DropBox 排队回退。

**范围**　只覆盖原 NAS 的裁剪镜像和私有宿主运行器，未验证仓库宿主入口整机运行、从零重建、完整应用集、正式控制台或 M1-11。Issue #8 开放，看板 In Progress，无开放 PR，未改远端。本轮为实施者自测，测试变更独立复核、最终提交独立审查和远端 CI 尚未覆盖。

### 交付前主机对照

2026-12-28 北京时间，代码提交 `a3df674a214b51c5cc7587ce553c384cb9ef1ed6`。仅在主机运行测试、核对本地留存证据。未启动容器，累计完整冷启动 100 次、集成 90 次、分阶段 37 轮。

| 时间 | 操作与预期 | 结果 |
|---|---|---|
| 20:19–20:21 | 运行启动与唤醒用例，在单独的临时副本中逐个引入四类缺陷。每次先验证未改脚本能通过同一用例 | 37/37 通过。第二批另给 600 秒、仅回读选择器、首次唤醒前漏查身份、错读 stat 第 23 字段均使相应用例失败。临时副本已回收 |
| 20:21 | 在两端联动夹具中，第 44 秒确认 Launcher3，分别在第 55 至 60 秒恢复 32 个任务名额。按每次等待再采样 1 秒和唤醒后等待 2 秒推算允许的操作 | 六组均按预期停止。第 55、56 秒恢复可先唤醒，第 57 秒及以后恢复不唤醒。第 58 秒恢复只启用媒体包，第 59、60 秒恢复均不启包。六组均未发布 home。另测四个有效截止值，正常路径均通过 |
| 20:22–20:23 | 对照 I12r、I12s 主辅报告，复算 I12s 的 12 份工作区文件、5 份留存证据摘要，核对焦点、集合 MIME、容器事件及 5,298 行主组采样 | 摘要一致。I12s 采样最高 501 个任务，最终峰值计数为 504，按后者记录。两组最终限额及 OOM 计数均为 0。I12r 同镜像仍保留 1 次任务限额事件 |

交付自查未重新访问 NAS。截图间隔与逐条绑定沿用 [I12s 整机记录](#i12s-整机复验)。测试变更独立复核与最终提交审查仍待完成。

### I12t 仓库入口独立复核

2026-12-28 北京时间，Issue #8，M1-03。NAS 独立 Git 副本的基线为 `0228f2196e2fdb6ddc9673cd973a5e7ef1237e86`，候选为 `27e82f000e4291d41b16aa469e5c07b791aef8e9`。两端与 GitHub 分支一致。直接执行 `bash "$desktop/run.sh" "$image" --check`，入口 SHA-256 为 `3f8d94ff772a6b3ee03ce21296bd0c801f6c858c29a2b52e022aba200ed45a31`。复用 [I12r](#i12r-共享截止时间) 的镜像及配额，独立空白 tmpfs、断网、只读根和私有 cgroup。读回 boot、welcome、health、live 四个脚本与候选逐字节相同。与 I12s 的私有入口相比，仓库入口没有额外的网络快照、健康追踪或 DropBox 元数据观察，也没有运行外部集合探针。

| 北京时间 | 操作及证据 | 恢复与累计次数（完整、集成、分阶段） |
|---|---|---|
| 22:14 | Git 差异检查通过，核对镜像 ID、父层和四个脚本，以及 I12s 输入清单 | 只读提取副本未启动且已删除，100、90、37 |
| 22:14:57–22:16:22 · I12t | 五个进程身份已记录，12 包停用后、首包恢复前退出 1。`boot.sh:262` 拒绝非零任务事件。主峰值 504 个任务、1056964608 字节，任务 max 1、内存 max 291。辅助峰值 6 个任务、9891840 字节，两项 max 均为 0。两组无 OOM 或 kill。PackageInstaller 进程出现一次线程创建 Try again，不能据此单独确定触限原因。未进入唤醒。报告摘要前缀 `7447447b2341` | 主辅容器、卷、BinderFS、cgroup、管道和临时配置均已回收。101、91、37。下一轮只在宿主侧采样，观察触限时段 |

### I12u 同配额复拍

2026-12-28 北京时间 22:17:45–22:22:25。沿用 [I12t](#i12t-仓库入口独立复核) 的候选、入口、镜像与配额，重建独立空白实例。仅在宿主约每 100 毫秒读取主组计数和阶段标记，2,631 条采样。12 包停用后、首包恢复前峰值计数已达 500。此轮没有新增容器内探针。报告摘要前缀 `00e3dd3839ac`。

- 检查模式退出 0。第 113、264、266 秒均为 QuickstepLauncher 前台和用户 0 解锁，任务数 437、416、416。两次 720×1280 截图写入间隔 151.410834666 秒，摘要前缀 `a90302efd0ea`、`a0faaacefba7`，重新核对格式、校验和、透明度与颜色分布通过。七个包均恢复，一次上滑。从 welcome 起点到确认 home 为 17.42 秒，剩余 42.58 秒。
- zygote、zygote64、SystemServer、SystemUI、Launcher3 的 PID 和启动时刻依次为 `476:174730910`、`534:174731288`、`571:174731594`、`1024:174732982`、`1141:174733075`。属性 `ro.cm17.boot_server` 为 `571:534:174731594`。双开机属性均为 1、动画停止。netd 和 dnsresolver 均由 PID 377 发布，activity 和 network_management 由 571 发布。网络栈登记第 4 个回调。Keystore 通知先拒绝后允许，仅核验布尔结果。未见 Java FATAL、JNI FatalError、ANR 或 DropBox 排队，WebViewUpdateServiceImpl2 和 QuickstepModelDelegate 各有一次非致命空引用。
- 主峰值 500 个任务、972038144 字节，辅助 6 个任务、7258112 字节。两组任务 max、内存 low/high/max、OOM、OOM kill 和组 kill 均为 0。主辅容器、卷、BinderFS、cgroup、管道、临时配置和宿主采样进程均已回收。累计完整冷启动 102 次、集成 92 次、分阶段 37 轮。

**独立证据边界**　复核 I12s 的私有输入校验表、事件顺序、38 对启动与绑定、两次网络存活、集合 MIME、截图和主辅计数。其 root 查询 dnsresolver 被拒，系统 UID 首末均查得 PID 342，与调用方策略一致。I12u 的仓库入口没有采集对应的两次网络快照、完整绑定事件或集合 MIME，不能把 I12s 的结果移入 I12u。两轮直接执行仓库入口共一次通过，尚不能确认重复稳定性。

### 候选提交的 NAS 主机复核

2026-12-28 北京时间 22:22–22:27，沿用 [I12t](#i12t-仓库入口独立复核) 的两个 Git 修订。在 Android 回收后，使用 NAS 的本地构建镜像 `430451790c5b`，新建断网、无额外能力的 2 核、1 GiB、512 任务测试容器。SDK、设备和应用数据均未挂载。Python 3.11.18、OpenJDK 17.0.19、Clang/LLD/clang-format/clang-tidy 19.1.7、CMake 3.31.6、Ninja 1.12.1。GoogleTest 1.17.0 归档与仓库固定摘要一致。r2 源码取 NAS 参考树的 NetworkManagementService.java，SHA-256 为 `c31ff2a881dc1d9ee9ff9bb0760d523095e56ad5d13b4ea7b244aa9dba1bac9e`。

| 对照 | 原始汇总和判定 |
|---|---|
| 干净检出 | `git diff --check origin/main...HEAD`、锁定清单、pip check、clang-format 与 clang-tidy 通过。Debug 和 sanitizers CTest 各 2/2。测试前后候选工作树干净 |
| 设置 `CM17_NETWORK_READY_SOURCE`，运行 `build/venv/bin/python tools/check.py --lint` | `Ran 323 tests in 76.925s`，`OK (skipped=3)`。320 项通过。原始库差分、展开表和 EGL 完整构建缺私有输入。另跑 DropBox 9/9、r2 网络就绪 11/11，均无跳过 |
| 取消该变量，同一命令 | `Ran 312 tests in 74.422s`，`OK (skipped=4)`。309 个方法通过，3 个方法缺私有输入。第 4 条是 r2 的 setUpClass 整组跳过，未计入 312 个方法。加 2 项 C++ 即[基础公开通过数](../testing/README.md) 311 |
| 启动与唤醒 37/37 | 分别在私有临时副本引入重置第二批时限、跳过媒体回读、设置后漏身份检查、漏健康检查后的时限、漏启包或首次唤醒前时限、误读 stat 第 21 或 23 字段，8 份均被检出。第 54–60 秒恢复余量的 7 组对照中，仅第 54 秒恢复能在截止前确认 home，第 57 秒起不唤醒，第 59 秒起不启包 |
| 最终资源判据 | 直接抽取 [run.sh](../../aosp/container17/desktop/run.sh) 的 events 函数，与基线相同。任务 max、OOM、OOM kill 分别单独置 1 均拒绝。仅内存 max 为 1 或 291 时仍返回 0。零限额验收另查两组完整计数。I12u 均为 0 |

主机编译容器内存峰值 1 GiB、内存 max 1870，任务峰值 36、任务 max 0，未发生 OOM 或 kill。与 Android 两轮分开记录。构建容器和 cgroup 已回收，新增 Android 启动 0 次，累计 102、92、37。Issue #8 开放，看板 Review，PR #9 为草稿，候选的四项远端检查通过。未更新远端。

## 2026-12-29 · Issue #11 冷启动稳定性

### 主辅资源计数回归

北京时间 01:02。在原 NAS 独立目录，基线 `0dfc2493bea712c73760c38c8854d1a96cfd9907`。复核 I12t、I12u 两份报告摘要和停包标记。运行 `python3 -B -m unittest discover -s aosp -p test_nas_supervisor.py -v`，以临时文件和 Docker 替身执行真实回收路径。原入口 10 项中 8 个子用例失败。主辅组各自的内存 max 为 291、缺失、零与非零重复，以及任务 max 冲突时均误报通过。改为对同一份事件读数打印并核验后 10/10 通过，原始错误码与回收顺序保留。无容器、卷或挂载，临时目录已回收，新增启动 0 次，累计完整 102、集成 92、分阶段 37。主机对照未验证 Android 峰值改善。

### 广播队列配置与封装

01:04–01:05，核对锁定 r2 `frameworks/base` 的 `008444ab4b0b846a884dcbe6de97d8d5cd4e7451`。`BroadcastConstants.getMaxRunningQueues` 对普通上限和紧急保留数求和，`BroadcastQueueImpl.updateRunningListLocked` 仅在达到普通上限后允许紧急队列继续进入。I12r 触限前后同一个 13 毫秒样本中主组任务从 500 到 497，峰值从 500 到 504，任务限额由 0 到 1。采到 SystemServer 191、SystemUI 51、Launcher3 36、DeviceLockController 20、Messaging 12 个线程。I12s 也观测到多个接收者并发。单个样本不能确定谁触发了限额。I10j 的单队列曾在不同负载下失败，现针对 I12r 的停包和恢复配置重测。

在 NAS 执行 `python3 -B -m unittest discover -s aosp -p test_nas_boot.py`。配置与两条异常回读共 3 个子用例先失败，普通队列 1、额外紧急 0 并在双 Zygote 启动前读回后 10/10 通过。未启动的封装副本仅替换 boot.sh，核对父层、配置和四个脚本内容与权限，两个副本均已移除。新增启动 0 次，累计 102、92、37。候选 `sha256:25dc8fdbf7fb03734c34acbd97a2bd00797d8845dfadb0a0ebb3cb567b9d0b4b`，boot.sh 摘要 `8c76715e40caaadb3cba82aefe73af94d872fa262306f627090bab91b5be321a`，run.sh 摘要 `80ae655f01f8c2e0d280cd7858a0d789bf3fdb126f83bcf749c9551174b43ed3`。

### I13a 单队列冷启动

| 北京时间 | 操作与证据 | 计数与恢复 |
|---|---|---|
| 01:06:00–01:11:21 | 原 NAS，I12r 上仅替换启动脚本，主辅配额不变。仓库入口 `bash "$desktop/run.sh" "$image" --check`，12 包停用、7 包恢复，两个队列配置回读 1 和 0。第 126、279、280 秒完成桌面检查，任务 444、423、422。截图间隔 150.815 秒。主组峰值 501/504、1056964608 字节，任务 max 0、内存 max **592**。辅组峰值 6/8、12357632 字节，两类 max 均为 0。均无 OOM 或 kill | `--check` 退出 1，未打印通过，连续成功 0/5。容器、卷、BinderFS、两个 cgroup 和管道均已回收，宿主 Unix 队列仍为 512。累计完整冷启动 103、集成 93、分阶段 37 |
| 01:07–01:10 | macOS 独立检出，LLVM 23.1.7、JDK 17.0.18、Python 3.11.9，指定已锁定 r2 网络管理源码。`build/venv/bin/python tools/check.py --lint` 的 Python 326 项中 323 项通过，私有库原始差分、展开表和 EGL 完整构建 3 项跳过。格式与静态分析通过，Debug 与 sanitizers CTest 各 2/2 | 与整机复测分开执行，无新增启动或容器 |

报告 SHA-256 为 `cb6bc69fa45f45c229dd47d3e8ae59e85dfd01f1228d9372561d92ab4b86e859`。首次观察到首包已恢复时，主组内存 max 已为 424。启动日志中有 35 条启动记录、2 次空引用，未匹配 Java FATAL、JNI FatalError、ANR 或 pthread_create。尚未逐项核对绑定，不能与 I12s 拼接。主组峰值只留 3 个任务名额，单队列不能保证通过。下一步用同一启动配置对照 ART 前台堆增长余量并记录 GC 开销，再根据证据决定是否保留单队列。

### I13b 前台堆配置与启动证据准备

- 01:15–01:17，回读 I13a 报告与属性。主组原堆配置 8m、96m、256m、0.75、512k、8m，未设置 `ro.config.low_ram` 和前台增长属性。35 次启动、29 个进程名，日志记录 15 次 GC，所列 total 合计 1891.740 毫秒（含 dex2oat，非暂停总时长）。阶段 1000、原 SystemServer 的 Keystore 派生通知 allow=1、离线网络回调 4 可见。两次空引用分别在 WebView 文件锁页失败和 Launcher3 统计回调注册处，I12t、I12u 也有同类记录。I13a 未留 events 缓冲区或逐时段内存构成，无法追认完整绑定、首次触限时间或触限进程。
- 核对锁定 r2 的 frameworks/base `008444ab4b0b` 中 AndroidRuntime.cpp 与 art `17abc0efe3aa` 的 runtime_options.def、parsed_options.cc、runtime.cc、gc/heap.h、gc/heap.cc。非低内存模式下默认 2.0 加 1，选项允许 0.1 到 5.0。设为 0.1 时前台系数为 1.1，非 sticky GC 按利用率和最小、最大空闲值计算增长余量后乘此系数。并不直接回收物理内存。
- 01:17–01:19，macOS 的启动测试先有 2 个子用例失败，绑定检查缺失使 2 项报错。配置读回、首末服务归属检查与按原 SystemServer、用户、进程号和进程名比对启动和绑定事件后，启动、监督、证据各 10/10、10/10、5/5。NAS 首次暂存漏 build.sh 与 app_mirrors.sh，监督 2 项报错。新目录补齐后 25/25。只读封装副本拒绝 docker cp，未启动即移除。重新以未启动的可写封装副本只替换 boot.sh，25/25，回读四脚本内容和权限、父层与配置一致，临时副本均回收。运行时仍使用只读根。新增启动 0 次，累计 103、93、37。
- I13b 仍从 I12r 封装，镜像 `sha256:804585cbea570517b66f5d7e23f628cd9f12412c2cc5c22d794d176b09b0d415`，boot.sh `97cb4ef8b568aa890e24b0a2cdb198b59d7648142c0eb8a4787141d83c84bd7f`，run.sh `1b8e556049178943c3852881cb1716820ebf9b3c7197ec04aa1e75cee5a31a03`。相对 I13a 启动阶段只调整前台堆增长，另在桌面确认后复核服务和绑定，宿主只读采样本轮 cgroup。

### I13b 前台堆余量对照

北京时间 01:19:55–01:24:49，原 NAS，独立空白数据。沿用 I13a 的普通队列 1 和紧急保留 0，新增前台堆增长配置与启动脚本强制回读。仓库入口 `--check`，主辅资源与包组不变。原五进程和解锁桌面检查在第 94、258 秒通过，任务数 471、420。首末四项 Framework 服务同属原 SystemServer，netd 与 dnsresolver 同属原离线进程，网络管理两次报告存活。首张截图有效，第二次调用 system_user 失败，报 `Invalid desktop screencap header or size`，输出文件为 0 字节。没有独立的 screencap 退出码，不能断言发生超时。**复拍不通过**，未到末次属性导出与绑定检查。

| 里程点 | 主组任务峰值 | 内存峰值 MiB | 内存 max |
|---|---:|---:|---:|
| 停包完成标记 | 447 | 909.9 | 0 |
| 开机完成广播日志约 11.49 秒后，首次观察到触限 | 477 | 1008 | 27 |
| 首包恢复标记 | 477 | 1008 | 27 |
| 联系人恢复后、第二批前 | 488 | 1008 | 27 |
| home 与最终 | 488 | 1008 | 79 |

首次非零采样早于首包恢复标记 4.429 秒，anon 602.9、file 301.2（含 shmem 101.0）、kernel 53.6 MiB。同期 SystemServer 196、SystemUI 63、Launcher3 34 个线程。联系人恢复后采到 482 个任务，含 acore 17 个线程。桌面保持期主组 `anon_thp` 为 230686720 字节，三个进程的 THP_enabled 均为 1。宿主采样仅使用本次私有 cgroup 和该组进程状态，2380 行，采样进程 CPU 1.63 秒，单次最长 44.233 毫秒，计数非原子。未证明大页导致触限。失败日志有阶段 1000、Keystore 派生通知 allow=1、4 个回调、33 次启动、2 条空引用。15 条已打印 GC 的 total 合计 1603.129 毫秒，不能据此推断全量 GC 开销。

主组 488/504、1056964608 字节，辅组 5/8、5955584 字节。任务 max 均为 0，辅组内存 max 0，均无 OOM 或 kill。退出 1，连续成功 0/5。两容器、卷、BinderFS、cgroup、管道、包装和采样进程全部回收，宿主 Unix 队列 512。报告 SHA-256 `1cbdd14db811fe4ac06320e7bb3696687ec75c7c71e6add317f09d1ae4a9503a`。累计完整 104、集成 94、分阶段 37。

01:21–01:24，macOS 同时用指定 r2 输入运行 lint。Python 328 项，325 通过、3 项缺私有输入跳过，Debug CTest 2/2、格式与静态分析通过。01:24 首次试图核验父镜像服务文件时因未见回收标记而中止，未创建副本。确认回收后用只读未启动副本核对原双 Zygote 服务及权限并移除。以上未新增启动。

### I13c 进程级大页对照准备

01:25–01:28，按 [Linux 内核的进程级 THP 说明](https://docs.kernel.org/admin-guide/mm/transhuge.html#process-thp-controls)验证进程内设置。仅对原双 Zygote 的两套参数启用。静态启动程序执行 PR_SET_THP_DISABLE，要求 PR_GET_THP_DISABLE 返回 1 后才原位 exec，保留初始 PID 和参数。未写全局设置。I13b 已确认真实服务参数。macOS 原生替身测试先缺少源文件，加入实现后 1/1，覆盖两套参数、错误命令、设置失败、错误回读和 exec 失败。截图失败时分别打印两段管道的退出码，并保留就绪后的失败事件供核验。

NAS 只读断网编译副本限 1 核、1008 MiB、32 个任务。首次临时目录不可执行，报 `Permission denied`，无 Android 启动。第二次仅为同范围编译副本的 tmpfs 添加 exec，保留 nosuid、nodev。无参返回 2，真实 prctl 设置、读回后在无 Android 的编译副本执行原路径按预期报 `No such file or directory`，返回 4。两轮 NAS 启动、监督和绑定主机测试均 25/25。核对父镜像、配置、层次、脚本字节与权限。除 boot.sh 外只更新两份 Zygote 服务并增加静态启动程序。编译、封装与回读副本均已移除。新增启动 0 次，累计 104、94、37。

镜像 `sha256:90113d6796dbe7ff97c91afb82711d7e2b86e8c993ca9283efecb704456368a2`，父镜像 I12r。boot.sh、run.sh、cm17-zygote-pages 的 SHA-256 依次为 `845eaaf868a17200229b270073d3541840953a01226d0504eea36ca8e8c5088a`、`bf18680de520b140109aca1892ea6f03a0e8026f572794e32a9255b997c6dacb`、`bbd44cf9ffa7f1b5fcfc14f552027e133800c4df696c1788e89cb530d3a55467`。

### I13c 双 Zygote 页策略复测

北京时间 01:28:47–01:34:11，原 NAS，从独立空白数据运行仓库 `--check`。提交 `f2b19507cbf793e535a9c8b93822a9112f49969e`，镜像 `sha256:90113d6796dbe7ff97c91afb82711d7e2b86e8c993ca9283efecb704456368a2`，配额、网络与包组不变。第 93、251 秒确认桌面，复拍未通过。启动绑定 33/33。主组任务 483/504、内存 1056964608 字节，任务与内存 max 0/322。辅组任务 6/8、内存 12730368 字节，两项 max 0。均无 OOM 或 kill。

停包、首包恢复、第二批前、就绪的首次可见标记处累计峰值（任务 / MiB）分别为 443 / 961.77、478 / 1008.0、479 / 1008.0、483 / 1008.0。主组采样中 anon 最大 498.3 MiB，其中 anon_thp 单独峰值 26.0 MiB。宿主采样 `samples 2339 cpu 1.676 seconds 298.34`。日志中 20 条 GC 的 total 共 4650.039 毫秒，空引用 2 次。报告 SHA-256 `754149afb78c67c177ec4e2b514859a9cdef5fe10ac2ce4640cd956fb0c60315`。失败摘要 `ValueError: Invalid desktop screencap header or size；last screenshot failed: screencap=124 capture=1`。入口退出 1。容器、卷、BinderFS、cgroup、管道与采样、包装进程已回收，宿主 Unix 队列 512。累计完整 105、集成 95、分阶段 37，连续成功 0/5。

I13c 的 33/33 来自对失败时保留的主日志和 events 运行同版绑定检查，含 shell。阶段 1000、原 SystemServer 解锁密钥派生通知、4 个网络回调和两次服务归属通过。第二次截屏命令返回 124，空文件未计入复拍，未到末次属性检查。结束后读到宿主 IO full avg10 为 48.89%，缺少同期归因证据。未改 12 秒命令超时。01:32 桌面期额外执行一次只读挂载查询，核实两个卷的挂载根、只读标志与无嵌套挂载。01:30:13.276 首次观察到主组内存 max 42，anon 483.6、file 470.0、其中 shmem 93.4、kernel 54.4 MiB，先于首包恢复标记 9.075 秒。双 Zygote 与 SystemServer 三个 THP 标志均为 0。观察到匿名页峰值低于 I13b，但两轮文件缓存状态不同，不能据此确认改善幅度。

同版 macOS 自测 01:28–01:31，启动、监督、绑定及原生页策略定向 26/26。指定 r2 的 lint 通过，Python 329 项中 326 通过、3 项缺私有输入跳过。Debug 和 sanitizers CTest 各 2/2。新 C 文件另跑 clang-format。统一 lint 的 clang-tidy 范围为 tests/host 的 C++，不涵盖 NAS 静态程序。零新增启动。

### I13d 私有只读卷缓存对照准备

01:32–01:36。I13c 的挂载查询确认 /apex 与 /system/framework 是两份独立只读卷。按 [posix_fadvise](https://man7.org/linux/man-pages/man2/posix_fadvise.2.html) 的 DONTNEED 语义，在设备配置服务就绪后只对这两份新卷的普通文件发出缓存回收建议，跳过小于 64 KiB 的文件、符号链接和下层挂载。挂载身份、只读、嵌套和配对异常直接拒绝。不读用户数据，不写宿主参数。建议成功不等于实际回收。可能增加后续读盘，需对照时延、触限事件和复拍。

macOS 先复现缺少检查，测试初版又把 local 放在函数外，修正测试环境后 10 组挂载正反例通过。启动、监督、证据与原生页策略定向 27/27。NAS 01:34:53–01:35:38，同范围 26/26（不含 macOS 原生替身）。两个隔离编译副本串行执行，静态程序均为 x86_64。核对镜像配置、父层、变更清单、安装权限及回读摘要。Zygote 启动程序因编译文件名变化，与 I13c 文件摘要不同，源码与 ELF .text 内容一致。编译、封装和回读副本已回收，无新增启动，累计 105、95、37。01:35:54 宿主 IO full avg10 为 40.31%。

I13d 候选以 I12r 为父，镜像 `sha256:034362ff81e37c8dfbe45d5104041ef6e03d077b7f9b8d961f401d50a0d0504d`。boot.sh、run.sh、cm17-zygote-pages、cm17-boot-cache 的 SHA-256 依次为 `fd5e6a63eb516866a114f241d498c3120d6459ebe852b6a02072787291def8e7`、`bf18680de520b140109aca1892ea6f03a0e8026f572794e32a9255b997c6dacb`、`2f70e1761369b890dead2368839cbc9c14634a6b11ce257d6a0f19380fe91eb5`、`30b675b3038a67e0d709ed328e2b6739684f16193053d562ec9f90222ceda7f6`。

### I13d 私有只读卷缓存复测

北京时间 01:36:23–01:41:33，原 NAS，独立空白数据，仓库 `--check`。候选 `a728992ccbc2f561196ebb0a53830ae61b5f92c0`，镜像与上节一致，配额与停包清单不变。原五进程均有初始身份记录，双 Zygote 和 SystemServer 的 THP_enabled 均为 0。开机最高观察到阶段 600，停用 12 包后报 `cm17-desktop timeout prop sys.boot_completed 1`、`cm17-desktop exit=1 phase=launcher line=25`。恢复 0 包，未到桌面、解锁、复拍或末次绑定检查。主组任务峰值 425/504，内存峰值 1056964608 字节，任务与内存 max 分别为 0、5790。辅组峰值 6/8、12734464 字节，两项 max 均为 0。均无 OOM 或 kill。

| 北京时间 | 本轮证据 |
|---|---|
| 01:38:54.991 | 首次采到 SystemServer 身份标记。主组任务 104，内存用量 877334528 字节，内存 max 0 |
| 01:38:59.960–01:39:09.394 | 原 SystemServer 的 StartPackageManagerService 计时段。01:39:05.215 首次采到内存 max 18，任务 148、峰值 154。anon 264.98、file 714.59（含 shmem 56.22）、kernel 27.71 MiB。inactive_file 364.98 MiB。与包管理器启动重叠，不能定位到单个文件或进程 |
| 设备配置就绪后、音频启动前 | /apex 446 个、/system/framework 85 个文件发出缓存提示，主组用量从 1051795456 到 928985088 字节。前后差 117.12 MiB，包含并发工作。脚本缺精确时标，不能确定该操作对限额次数的净影响 |
| 01:39:41.629 起 | 启动阶段 600。Settings 的 FallbackHome 因包状态变化被回收，重新启动后又以 empty 被回收。停包结束时主组任务峰值 415，内存 max 已为 5182。未见阶段 1000 或开机完成广播。尚不能确定超时原因 |

主组采样共 945 行，采样进程 CPU 0.692 秒，anon 峰值 510.3 MiB、anon_thp 单独峰值 72 MiB。01:39:22 宿主 IO full avg10 为 43.14%，高 I/O 压力是需要控制的条件。失败日志中有 11 次进程启动、1 次空引用，12 条已打印 GC 的 total 共 1105.35 毫秒。未匹配 Java FATAL、JNI FatalError、ANR in 或 pthread_create failed。报告 SHA-256 `c6fa129ca3054a4d0c4e5edb05345266a504a416e6ba065de955861bf424c1e9`。入口退出 1，容器、卷、BinderFS、cgroup、管道、包装与采样进程均已回收，宿主 Unix 队列 512。累计完整 106、集成 96、分阶段 37，连续成功 0/5。

01:36–01:39，macOS 同版 `build/venv/bin/python tools/check.py --lint` 含指定 r2 输入，Python 330 项中 327 项通过，原库差分、展开表、EGL 完整构建 3 项缺私有输入跳过。格式与静态分析通过，Debug 与 sanitizers CTest 各 2/2。主机验证零新增启动。仅自测，未独立验证。

下一轮先把包管理器扫描与缓存提示的时间对齐，测量各类私有卷在扫描前后的文件页增长、读盘成本，同时复查 Settings 停包与 Launcher3 首帧的先后顺序。保留同版对照和失败轮，不放宽开机或截图时限。

### I13e 同镜像读盘与绘制时序

北京时间 01:55–01:56，复核 I13c、I13d 的报告、回收与失败日志。I13c 在 01:30:01.178 显示 FallbackHome，01:30:01.537 因停包回收 Settings。I13d 在 01:39:45.334 回收 Settings 前未见显示记录。01:55:17 宿主 IO full avg10 为 0.04%。复用 I13d 的提交、镜像和启动输入。新私有目录仅更新只读采样器，SHA-256 `2cc32215fd3ced8da915882ba5880055d9fdffe893df12c4220f4bff584369b4`。增加主组 io.stat、内存分项、主组和宿主压力与 kmsg 标记观测。准备零新增。

01:56:14–02:01:18，同一 NAS 上新空白断网副本，仓库 `--check`。主组 481/504、1056964608 字节，任务与内存 max 为 0/1334。辅组 6/8、12402688 字节，两个 max 均为 0。均无 OOM 或 kill。第 110、264、270 秒通过桌面检查，间隔 155.631 秒的两张截图通过。原五进程、用户 0 解锁、两次服务归属、网络管理、Keystore 通知、四回调、12 停 7 恢复、配置与 34/34 绑定（含 shell）通过。主组内存触限，退出 1。容器、卷、BinderFS、cgroup、管道、包装和采样进程已回收，宿主 Unix 队列 512。报告 SHA-256 `afc5cf299fb05fad70b545e74ccf6d3436a07387d8ea842406592252565aef78`。累计完整 107、集成 97、分阶段 37，连续成功 0/5。

| 北京时间 | 主组证据 |
|---|---|
| 01:56:49.941 | 启动参数交付后首样本。此前宿主 IO full avg10 从 0.21% 上升到 42.84%，缺少逐进程归因 |
| 01:57:15.413–01:57:17.541 | StartPackageManagerService 日志计时 2127 ms，两端相邻样本 file 337.03、344.86 MiB，内存 max 为 0 |
| 01:57:18.384 | 首次观察到两卷缓存提示及用量标记，446 和 85 个文件，操作前后读数 750305280、751632384 字节。并发下未见净下降 |
| 01:57:29.437 | 首次观察到内存 max 17，任务 261，anon 360.18、file 615.78（含 shmem 61.23）、kernel 31.45、inactive_file 184.76 MiB。距缓存标记 11.053 秒，同一逻辑块设备的主组累计读取从 299.68 增至 559.39 MiB，主缺页从 807 增至 1104 |
| 01:57:30.918–01:57:43.272 | 阶段 600 后，32.509 秒显示 FallbackHome，33.126 秒回收 Settings，33.242 秒采到停用确认。37.699 秒到阶段 1000，43.272 秒观察到 Launcher3 的 setClientSurface，此记录不能证明首帧已显示 |

停包完成、首包恢复、第二批前、就绪标记处主组累计内存 max 分别为 644、1226、1311、1311。采样 2100 行，进程 CPU 1.883 秒，最大采样间隔 0.517 秒。时间为宿主首次读到标记的时刻或转换为北京时间的日志时间。设备分层计数不能相加，无法由 io.stat 把读盘归到各个卷。I13d 和 I13e 的首次触限分处包管理器启动期间与结束以后。撤下固定时点的文件遍历，下一轮验证按主组用量请求回收。保留停包顺序，继续观察 FallbackHome。

### I13f 主组主动回收准备

01:57–02:03，原 NAS 只读检查确认内核的 cgroup 委派清单包含 memory.reclaim，主组上限仍为 1008 MiB。参考 [Linux cgroup v2 内存接口](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)和 [v6.18 的委派定义](https://github.com/torvalds/linux/blob/v6.18/mm/memcontrol.c#L4368-L4370)。I13e 触限样本的 inactive_file 为 184.76 MiB，后续仍有匿名页突增。试验从用量 864 MiB 起，每次请求回收 48 MiB，swappiness=0，最多 24 次。只在原私有组内操作。打开前核对宿主交付的设备号、inode 和硬上限，在程序独立的挂载命名空间内再次核对并打开目标，撤下临时挂载后才报告就绪。确认 home 后检查程序退出状态，保留硬限额和最终事件判据。未改停包顺序、网络、配额、宿主设置和时限。

macOS 启动与原生替身测试先失败 2 项，分别缺少前置启动及退出检查、旧程序仍遍历文件。改后两项通过，进一步覆盖回收门槛两侧、组身份不符、委派失败、错误上限、坏计数、部分回收、短写及次数上限。02:02:33–02:02:41，NAS 定向 26/26，沿用 I13e 宿主采样器。断网隔离编译并从未启动的 I12r 新副本封装，核对父层、原配置、差异清单、权限及回读字节。两份编译副本与封装、回读副本已回收。准备零新增，累计完整 107、集成 97、分阶段 37。

镜像 `sha256:a582aee269f1fc1b4b959782717f07583d9fc47cd536e8585febe2d10d65f2c6`。boot.sh、run.sh、cm17-boot-cache 的 SHA-256 分别为 `4214c8d9c01d0b78fc102a5ecf146511eceb80a4b4e1e4d53b43aa4d305177ec`、`bf18680de520b140109aca1892ea6f03a0e8026f572794e32a9255b997c6dacb`、`e11e638c09197ab022431a26eb6c8e339f236739816a883653bd1ba3e20bb1fc`。cm17-zygote-pages 与 I13d 逐字节一致。

02:01–02:03，首次主机 lint 的 331 项测试中，唤醒脚本截取测试有 37 个失败子例，均报 `cache_pid: unbound variable`。截取范围从缓存程序启动后开始，测试没有提供子进程。用真实短命子进程覆盖 wait 成功、失败，补测已确认 home 但子进程失败时必须拒绝 ready。两组定向测试通过。没有修改已封装的启动输入，未新增启动。

02:03:50–02:05:50，修正唤醒测试后，macOS 同版含指定 r2 输入的 `build/venv/bin/python tools/check.py --lint` 通过。Python 331 项中 328 项通过、3 项缺私有输入跳过（原库差分、展开表、EGL 完整构建）。Debug 和 sanitizers 的 CTest 各 2/2。主机 C++ 格式与静态分析通过。两份启动程序的 C 源码另经 clang-format 和替身测试，主机 sanitizers 预设不覆盖 Android 静态启动程序。主机检查零新增启动。

02:06:56–02:07:01，另用 macOS clang 的 `-fsanitize=address,undefined -fno-sanitize-recover=all` 编译并执行两份 C 程序的主机替身，2/2 通过。未替代真实 Linux 挂载和内核行为验证，新增启动 0 次。

### I13f 主组主动回收

北京时间 02:04:11–02:09:15，原 NAS，提交 `d611158056c6b31baf1ae2f661dc8be273cdfa08`，镜像 `sha256:a582aee269f1fc1b4b959782717f07583d9fc47cd536e8585febe2d10d65f2c6`。使用 I13f 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 120、273、275 秒桌面检查通过，复拍相隔 151.271 秒，进程启动与绑定 33/33（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 495/504、925114368 字节，任务和内存 max 为 0/0。辅组峰值 6/8、7778304 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 440 / 879.73、495 / 882.26、495 / 882.26、495 / 882.26。宿主 IO full avg10 在交付前最高 44.56%，主组采样期间最高 43.92%。采样结束时主组 pgmajfault 为 1407。anon 采样峰值 530.8 MiB。回收请求 6 次，部分返回 0 次。首次观察到回收标记在 02:05:22.234，相邻读数 853.78 MiB。日志记录 19 条 GC，所列 total 合计 2677.18 毫秒，空引用 2 次。采样器 `samples 2208 cpu 2.203 seconds 302.88`。退出 0，报告 SHA-256 `0ce09c5363accad68d5e5acd5953fe4e05c4ad2e34f00f3046292a91b9d09cda`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 108、集成 98、分阶段 37，连续成功 1/5。

### I13g 主组主动回收

北京时间 02:09:53–02:11:11，原 NAS，提交 `d611158056c6b31baf1ae2f661dc8be273cdfa08`，镜像 `sha256:a582aee269f1fc1b4b959782717f07583d9fc47cd536e8585febe2d10d65f2c6`。使用 I13f 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。已记录双 Zygote、SystemServer、SystemUI。02:11:05.105，原 SystemServer 为 Launcher3 记录一次启动。02:11:05.206 观察到 `cm17-desktop exit=1 phase=launcher line=69`，对应 remember 的第二次 pidof 调用。未记录 Launcher3 身份，无停包和恢复，未通过桌面、复拍、服务及绑定检查。未采到回收请求，也未到正常停止标记。以下峰值来自入口开始清理时的报告。主组峰值 423/504、908738560 字节，任务和内存 max 为 0/0。辅组峰值 6/8、7675904 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 缺、缺、缺、缺。宿主 IO full avg10 在交付前最高 37.38%，主组采样期间最高 37.38%。采样结束时主组 pgmajfault 为 1309。anon 采样峰值 497.5 MiB。回收请求 0 次，部分返回 0 次。日志记录 15 条 GC，所列 total 合计 894.127 毫秒，空引用 1 次。采样器 `samples 680 cpu 0.47 seconds 72.9`。退出 1，报告 SHA-256 `686f20a9d01efd92396b1a42076269899845601d81c2322b16cedf45cf7465cc`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 109、集成 99、分阶段 37，连续成功 0/5。

失败后监督器先读计数，再取诊断日志。02:11:06.337 的私有采样已达 449 个任务，内存峰值也继续增长到 919691264 字节。不能把入口报告的 423 当作整段运行的最高值。第一组读数不足以确认回收前最后一刻的计数。未见 Launcher3 重启或死亡记录，缺少失败时的查询状态与进程事件，不能确认进程改名或重启。下一步在两次严格身份查询之前先核实原 SystemServer 的 Launcher3 启动及绑定事件，用该 PID 约束首次成功查询，保留缺失、替换、重复和重用拒绝条件。

### I13h 应用身份时序准备

02:11–02:13，I13g 在原 SystemServer 记录 Launcher3 启动约 102 毫秒后采到身份检查失败。同一 PID 的应用初始化日志持续到 02:11:05.966，未见该应用的第二次启动。I13e、I13f 的 Launcher3 启动和绑定事件分别相隔 53 和 44 毫秒。时序支持在应用绑定后再查进程名，不能还原失败瞬间的名称。

macOS 新用例原先 28 个子例失败，首次调用直接查询进程名。改为在每个应用原有的等待预算内，先核对原 SystemServer 的用户 0 启动和绑定事件，再核对相同 PID、启动时刻及原父进程。两次成功查询之间缺失或更换进程仍直接失败。两组定向测试通过，含延迟绑定、错序、缺失、重复、错误用户与记录方、查询失败、PID 替换和启动时刻变化。未新增启动。I13f 后首次冷启动 I13g 失败使连续计数归零，累计完整 109、集成 99、分阶段 37。

02:13:31–02:13:59，NAS 启动、监督、证据测试 12/12、10/10、5/5。自 I12r 重新封装，父层、配置、变更文件和安装权限符合预期，脚本和静态程序已逐字节回读。编译、封装及回读副本已回收，零新增启动。镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`，boot.sh 的 SHA-256 为 `5991b749a723bc21b14dc54cd650f6ab349f4b2f706316de3dae81dbcce9e40c`，run.sh、两份静态程序、Zygote 服务与宿主采样器均与 I13f 相同。

02:13:37–02:16:00，macOS 对 I13h 候选执行含指定 r2 的 lint。Python 332 项中 329 通过、3 项缺私有输入跳过（原库差分、展开表、EGL 完整构建），格式与主机静态分析通过，Debug 和 sanitizers CTest 各 2/2。主机检查零新增启动。I13h 未改原生程序。

### I13h 应用绑定后确认身份

北京时间 02:14:27–02:20:12，原 NAS，提交 `eefbb53ccd77df6a538a66ceec070042bb975461`，镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。使用 I13h 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 104、258、260 秒桌面检查通过，复拍相隔 151.303 秒，进程启动与绑定 33/33（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 488/504、920670208 字节，任务和内存 max 为 0/0。辅组峰值 6/8、11997184 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 438 / 878.02、475 / 878.02、488 / 878.02、488 / 878.02。宿主 IO full avg10 在交付启动参数前最高 63.84%，主组采样期间最高 48.57%。采样结束时主组 pgmajfault 为 2592。anon 采样峰值 509.7 MiB。回收请求 18 次，部分完成 0 次。首次观察到回收标记在 02:16:33.942，相邻读数 819.32 MiB。日志记录 16 条 GC，所列 total 合计 1431.409 毫秒，空引用 2 次。采样器在 343.76 秒内记录 1997 条样本，消耗 CPU 时间 1.864 秒。退出 0，报告 SHA-256 `f40d29ea211aa3d9345c11cd5bff6f1186e428f574bb73b166c1b711e1edcb12`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 110、集成 100、分阶段 37，连续成功 1/5。

### I13i 应用绑定后确认身份

北京时间 02:20:26–02:25:38，原 NAS，提交 `eefbb53ccd77df6a538a66ceec070042bb975461`，镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。使用 I13h 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 128、281、283 秒桌面检查通过，复拍相隔 151.239 秒，进程启动与绑定 34/34（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 498/504、925597696 字节，任务和内存 max 为 0/0。辅组峰值 6/8、8060928 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 440 / 873.31、498 / 882.72、498 / 882.72、498 / 882.72。宿主 IO full avg10 在交付启动参数前最高 48.46%，主组采样期间最高 47.29%。采样结束时主组 pgmajfault 为 1337。anon 采样峰值 506.1 MiB。回收请求 4 次，部分完成 0 次。首次观察到回收标记在 02:21:38.043，相邻读数 831.84 MiB。日志记录 19 条 GC，所列 total 合计 2911.026 毫秒，空引用 2 次。采样器在 310.67 秒内记录 2293 条样本，消耗 CPU 时间 2.222 秒。退出 0，报告 SHA-256 `3f70212ca438f491e6d6c1286aa4c0d0a2c607cbdfdfd69644db854456550fb9`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 111、集成 101、分阶段 37，连续成功 2/5。

### I13j 应用绑定后确认身份

北京时间 02:25:58–02:30:43，原 NAS，提交 `eefbb53ccd77df6a538a66ceec070042bb975461`，镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。使用 I13h 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 113、264、266 秒桌面检查通过，复拍相隔 151.327 秒，进程启动与绑定 33/33（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 496/504、897056768 字节，任务和内存 max 为 0/0。辅组峰值 5/8、5480448 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 438 / 772.3、496 / 829.3、496 / 855.5、496 / 855.5。宿主 IO full avg10 在交付启动参数前最高 34.62%，主组采样期间最高 34.62%。采样结束时主组 pgmajfault 为 562。anon 采样峰值 565.0 MiB。未发出回收请求。日志记录 16 条 GC，所列 total 合计 2589.868 毫秒，空引用 2 次。采样器在 284.31 秒内记录 2112 条样本，消耗 CPU 时间 2.125 秒。退出 0，报告 SHA-256 `f0fac3f456322d544c40b1bc02f5bc28cd3839dc9324a2728390bba602ca0075`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 112、集成 102、分阶段 37，连续成功 3/5。

### I13k 应用绑定后确认身份

北京时间 02:31:05–02:35:51，原 NAS，提交 `eefbb53ccd77df6a538a66ceec070042bb975461`，镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。使用 I13h 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 117、269、270 秒桌面检查通过，复拍相隔 151.259 秒，进程启动与绑定 34/34（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 499/504、899272704 字节，任务和内存 max 为 0/0。辅组峰值 6/8、6750208 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 439 / 739.78、499 / 848.5、499 / 857.61、499 / 857.61。宿主 IO full avg10 在交付启动参数前最高 38.47%，主组采样期间最高 36.75%。采样结束时主组 pgmajfault 为 730。anon 采样峰值 529.2 MiB。未发出回收请求。日志记录 18 条 GC，所列 total 合计 2950.27 毫秒，空引用 2 次。采样器在 284.57 秒内记录 2162 条样本，消耗 CPU 时间 2.251 秒。退出 0，报告 SHA-256 `db8c617660a56ea3b22b1fb2789547e3dd0c0d8e513f06c26d3a68d647b3d97a`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 113、集成 103、分阶段 37，连续成功 4/5。

### I13l 应用绑定后确认身份

北京时间 02:36:12–02:40:20，原 NAS，提交 `eefbb53ccd77df6a538a66ceec070042bb975461`，镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。使用 I13h 的脚本、配额、包清单和采样器，新建独立空白断网副本，仓库入口 `--check`。第 80、231、233 秒桌面检查通过，复拍相隔 151.199 秒，进程启动与绑定 33/33（含 shell）。原五进程、解锁、焦点、两次服务归属和网络管理、阶段 1000、Keystore 派生通知、四回调、配置、12 停 7 恢复、健康与回收检查通过。主组峰值 483/504、763805696 字节，任务和内存 max 为 0/0。辅组峰值 6/8、8257536 字节，两项 max 为 0。均无 OOM 或 kill。

停包完成、首包恢复、第二批前和就绪标记处累计峰值（任务 / MiB）依次为 447 / 661.46、474 / 719.94、483 / 723.17、483 / 728.42。宿主 IO full avg10 在交付启动参数前最高 32.53%，主组采样期间最高 32.53%。采样结束时主组 pgmajfault 为 218。anon 采样峰值 530.9 MiB。未发出回收请求。日志记录 17 条 GC，所列 total 合计 2932.13 毫秒，空引用 2 次。采样器在 246.8 秒内记录 1716 条样本，消耗 CPU 时间 1.468 秒。退出 0，报告 SHA-256 `4507ac2ab422208e84258b57f73013f676cf935d8bc8f34341ed8c9bed626bc9`。容器、卷、BinderFS、cgroup、管道、采样及包装进程已回收，宿主 Unix 队列 512。累计完整 114、集成 104、分阶段 37，连续成功 5/5。

### I13h 至 I13l 连续五轮复核

2026-12-29 北京时间 02:42:56 起，原 NAS 只读回放，未新增启动。五轮使用同一候选 `eefbb53ccd77df6a538a66ceec070042bb975461`，同一镜像和输入，包装脚本逐字节一致。五个实例标记和报告摘要各不相同。原入口和采样器观察到的主组峰值一致，全部样本任务及内存 max 为 0。用同版证据工具对照五个原进程，167 次启动逐一匹配到绑定，10 张 PNG 解码并重新执行像素检查和编码，与各自原件逐字节一致。再次核对主辅容器、卷、BinderFS、cgroup、管道、包装和采样进程回收，宿主 Unix 队列 512。累计完整 114、集成 104、分阶段 37，连续 5/5。

| 轮次 | 包装器开始至结束 | 采样器启动至首份主组样本（秒） | 主组峰值（MiB） | 任务余量 | 回收请求 |
|---|---:|---:|---:|---:|---:|
| I13h | 345 秒 | 87.20 | 878.02 | 16 | 18 |
| I13i | 312 秒 | 31.09 | 882.72 | 6 | 4 |
| I13j | 285 秒 | 20.74 | 855.50 | 8 | 0 |
| I13k | 286 秒 | 16.79 | 857.61 | 5 | 0 |
| I13l | 248 秒 | 15.65 | 728.42 | 21 | 0 |

包装器耗时包括准备、复拍等待和清理。启动器的首次桌面耗时 80–128 秒从启动主容器前算起，不能用来代替用户从空白目录执行整条命令的等待时间。采样器首份主组样本在私有挂载与限额校验完成后取得，所列前期耗时与启动器计时有重叠。I13h、i 回收请求均未收到 EAGAIN。I13j 至 l 低于触发点，未发出回收请求。结果不能单独证明某项参数的收益。所有轮次各有两条空引用日志，I13h 对应锁页与统计回调，未见本次检查所列的致命异常。

[PR #12](https://github.com/dx2331lxz/cloudmobile/pull/12) 最初提交审查时的候选为上述 SHA。提交内记录截至 I13h 准备，实测结果另存，脱敏摘要同步到 [Issue #11](https://github.com/dx2331lxz/cloudmobile/issues/11)。

### PR 12 独立复核

2026-12-29 北京时间，Issue #11，M1-03。基线 `0dfc2493bea712c73760c38c8854d1a96cfd9907`，候选 `eefbb53ccd77df6a538a66ceec070042bb975461`。复核 20 份文件及原 NAS 的 I13h 至 I13l 归档。没有启动新实例。完整冷启动、集成、分阶段累计仍为 114、104、37。五轮自测记录保留，独立审查发现两处验收误报。

| 北京时间 | 环境与操作 | 证据、次数及恢复 |
|---|---|---|
| 09:33–09:35 | macOS 干净检出，带指定 r2 输入执行 `build/venv/bin/python tools/check.py --lint`，另运行 sanitizers 预设 | Python 329/332 通过，原库差分、展开表、EGL 完整构建缺私有输入跳过。主机静态分析和格式通过，Debug 与 sanitizers CTest 各 2/2。两份 C 程序的替身首次使用相对编译器路径，切换临时目录后报 `FileNotFoundError`。改用绝对路径，ASan 与 UBSan 2/2 通过。零新增启动 |
| 09:35–09:41 | 只读核对原 NAS 五份空白实例归档和输入。独立解析进程及事件、PNG 数据和校验和、服务快照与主辅计数 | 同一镜像、父镜像、20 项输入、五份相同包装脚本。167/167 绑定，10 张截图，间隔 151.199–151.327 秒。三次桌面焦点、原五进程、四回调、阶段 1000、12 停 7 恢复与网络存活证据一致。逐轮主辅记录零触限和 OOM。核对 10 个不同容器标识，回收凭据、卷、挂载、cgroup 与管道检查通过。零新增启动 |
| 09:39–09:42 | macOS 以 Docker 和日志替身执行候选的检查与回收路径，先后用简化及按实际组配额设置的计数文件对照 | 静态计数含失败退出码 36/36，服务归属与存活 11/11。主组健康检查、主组和辅组标签查询期间，分别将任务 max、内存 max、oom、oom_kill 从 0 改为 1。12 种场景均在删除前已有非零事件，仍返回 0 并打印 `PASS automatic desktop`。同一未绑定启动若在绑定快照内则退出 1，若首次出现在末次桌面查询中，仍报 `Verified process bindings 2/2` 且退出 0。正常两组对照分别通过 2/2 和 3/3。临时文件由测试回收，零新增启动 |
| 09:40 | macOS 对原回收程序使用独立挂载与写入替身，启用 ASan 与 UBSan | 24/24。覆盖两次组身份、错误上限、挂载及卸载失败、控制文件缺失、计数异常、门槛、部分回收、次数上限、父进程退出与超时。无真实挂载，临时目录已回收，零新增启动 |

核对主组 10,280 条采样，I13i、j、k 在停包完成后至首包恢复标记之间首次记录本轮任务峰值，I13h、l 在启包阶段首次记录。I13k 的峰值计数为 499，逐进程采样时最多观察到 493 个任务，不能将差额归到具体进程。五轮每轮各两条空引用，涉及锁页和统计回调。以上未发现五轮实际发生新增触限或漏绑的证据。首次审查请求修改。保留原计数，修复两处误报后按新提交重新验证与审查。

### PR 12 验收时序修复

2026-12-29 北京时间，M1-03，Issue #11。修复后按新提交重新累计连续五轮，原 I13h 至 I13l 仅对应旧候选。

| 环境与操作 | 结果及证据 | 次数与回收 |
|---|---|---|
| macOS，重放独立审查的两组替身，候选 `eefbb53` | 静态计数与退出码 36/36、服务 11/11。主组健康、主辅标签查询时新增四种事件均误通过（12/12），末次桌面查询单独发现未绑定 shell 仍报 2/2。普通 2/2、3/3 通过，较早缺绑定被拒绝 | 临时目录已回收，无新启动，累计完整 114、集成 104、分阶段 37 |
| macOS，新增删除前计数与桌面日志对照 | 原实现 14 个子例失败，含 12 项资源事件、末次多出未绑定启动、末次缺失已记录启动。修复后原审查替身误通过 0/12，静态计数与退出码 36/36、服务 11/11，早晚缺绑定均退出 1，正常 2/2 与 3/3 通过 | 主机临时目录已回收，零新增启动 |
| macOS，补测诊断执行期间计数变化及两份快照不一致 | 启动、监督和证据 30/30，诊断前快照保留，末次新增触限仍报错，原退出码 37 不变。Debug 和 sanitizers CTest 各 2/2。两份 C 程序 ASan、UBSan 替身 2/2，另复跑审查的回收替身 24/24 | 无真实挂载，零新增启动 |
| macOS 与原 NAS，锁定新候选 `e3bb6c12bf483aec63c7c15d8aae73fb677634ac` | macOS 带 r2 的 lint、格式和静态分析通过，335 项 Python 中 332 项通过，原库差分、展开表和 EGL 完整构建缺私有输入跳过。原 NAS 主机定向 30/30，核对旧五轮回收及镜像标识 | 预检无新启动，累计完整 114、集成 104、分阶段 37 |
| macOS，导出当前提交的主机用例，在临时副本分别撤去末次资源读取、诊断前快照、末次日志比对 | 原样 3 项通过。撤去对应逻辑后分别检出 12 个计数误判、1 个快照缺失和 3 个启动集合异常 | 临时目录已回收，零新增启动 |

### I13m 起的同版验收

原 NAS，2026-12-29 北京时间。提交 `e3bb6c12bf483aec63c7c15d8aae73fb677634ac`，复用镜像 `sha256:f9bb4a544863e31ddec037f1a9dfc00f5ad2dd325c2847e9ab57f53eaec11b75`。与 I13h 的 20 个输入相比，仅监督脚本、证据解析和监督测试有变化。输入清单 SHA-256 `507c509f9948abd7210a22a7884067428aea54296b49bf07b1fe44d76a4709f8`，包装脚本 SHA-256 `02fc4bcd36fedefad4097684e0a1241ca84fab4386b0823239c7a3b5f06a4542`。逐轮在独立空白数据上运行仓库入口 `bash "$desktop/run.sh" "$image" --check`，保持断网、只读根、独立 BinderFS、主辅 504/8 个任务与 1008/16 MiB、1.95/0.05 核、12 停 7 恢复和原时限。此前的五轮不计入此次连续次数。

### I13m 删除前计数与绑定

北京时间 09:54:04–09:58:44，沿用 [I13m 同版输入](#i13m-起的同版验收)。第 95、248、250 秒三次桌面检查通过，复拍间隔 151.203 秒。原五进程、用户 0 解锁、桌面焦点、首末服务及网络管理、阶段 1000、Keystore、四回调、12 停 7 恢复均通过。主日志与末次桌面日志的启动集合一致，用户 0 逐进程绑定 33/33（含 shell），两张截图重编码一致。诊断前主组四项计数及 1900 条主组采样的两项 max 均为 0。

主组峰值 482/504 个任务、919142400 字节，辅组峰值 6/8 个任务、10391552 字节。删除前按任务 max、内存 max、oom、oom_kill 顺序，主组 0/0/0/0，辅组 0/0/0/0。回收请求 6 次，部分完成 0 次，日志记录空引用 2 条。入口退出 0，报告 SHA-256 `a9a8aca6d56d0dfc6bb9c52dafb912442488596dd5b385c607aeb8cad4692680`。容器、卷、BinderFS、私有 cgroup、管道、采样和包装进程已回收，宿主 Unix 队列 512。累计完整 115、集成 105、分阶段 37，连续成功 1/5。

### I13n 删除前计数与绑定

北京时间 09:58:49–10:03:44，沿用 [I13m 同版输入](#i13m-起的同版验收)。第 121、272、276 秒三次桌面检查通过，复拍间隔 153.231 秒。原五进程、用户 0 解锁、桌面焦点、首末服务及网络管理、阶段 1000、Keystore、四回调、12 停 7 恢复均通过。主日志与末次桌面日志的启动集合一致，用户 0 逐进程绑定 35/35（含 shell），两张截图重编码一致。诊断前主组四项计数及 2229 条主组采样的两项 max 均为 0。

主组峰值 497/504 个任务、908644352 字节，辅组峰值 6/8 个任务、7311360 字节。删除前按任务 max、内存 max、oom、oom_kill 顺序，主组 0/0/0/0，辅组 0/0/0/0。回收请求 2 次，部分完成 0 次，日志记录空引用 2 条。入口退出 0，报告 SHA-256 `9f08a30200842af7dabc0f186bf7b5dd9f2f15eda423b70815840b3b42c8ceff`。容器、卷、BinderFS、私有 cgroup、管道、采样和包装进程已回收，宿主 Unix 队列 512。累计完整 116、集成 106、分阶段 37，连续成功 2/5。

### I13o 删除前计数与绑定

北京时间 10:03:49–10:08:31，沿用 [I13m 同版输入](#i13m-起的同版验收)。第 112、263、264 秒三次桌面检查通过，复拍间隔 151.203 秒。原五进程、用户 0 解锁、桌面焦点、首末服务及网络管理、阶段 1000、Keystore、四回调、12 停 7 恢复均通过。主日志与末次桌面日志的启动集合一致，用户 0 逐进程绑定 33/33（含 shell），两张截图重编码一致。诊断前主组四项计数及 2100 条主组采样的两项 max 均为 0。

主组峰值 495/504 个任务、844087296 字节，辅组峰值 6/8 个任务、7528448 字节。删除前按任务 max、内存 max、oom、oom_kill 顺序，主组 0/0/0/0，辅组 0/0/0/0。回收请求 0 次，部分完成 0 次，日志记录空引用 2 条。入口退出 0，报告 SHA-256 `6897b76456b353c27a740569a544fe8f879d2428eb8cd098d8e07858ed7e9857`。容器、卷、BinderFS、私有 cgroup、管道、采样和包装进程已回收，宿主 Unix 队列 512。累计完整 117、集成 107、分阶段 37，连续成功 3/5。

### I13p 删除前计数与绑定

北京时间 10:08:36–10:12:45，沿用 [I13m 同版输入](#i13m-起的同版验收)。第 81、232、233 秒三次桌面检查通过，复拍间隔 151.263 秒。原五进程、用户 0 解锁、桌面焦点、首末服务及网络管理、阶段 1000、Keystore、四回调、12 停 7 恢复均通过。主日志与末次桌面日志的启动集合一致，用户 0 逐进程绑定 33/33（含 shell），两张截图重编码一致。诊断前主组四项计数及 1733 条主组采样的两项 max 均为 0。

主组峰值 490/504 个任务、772632576 字节，辅组峰值 6/8 个任务、8523776 字节。删除前按任务 max、内存 max、oom、oom_kill 顺序，主组 0/0/0/0，辅组 0/0/0/0。回收请求 0 次，部分完成 0 次，日志记录空引用 2 条。入口退出 0，报告 SHA-256 `898ab894b11aea2968e891441d3b035c9136b15585a72da03aca1da6f35c02ec`。容器、卷、BinderFS、私有 cgroup、管道、采样和包装进程已回收，宿主 Unix 队列 512。累计完整 118、集成 108、分阶段 37，连续成功 4/5。

### I13q 删除前计数与绑定

北京时间 10:12:50–10:17:14，沿用 [I13m 同版输入](#i13m-起的同版验收)。第 96、247、249 秒三次桌面检查通过，复拍间隔 151.199 秒。原五进程、用户 0 解锁、桌面焦点、首末服务及网络管理、阶段 1000、Keystore、四回调、12 停 7 恢复均通过。主日志与末次桌面日志的启动集合一致，用户 0 逐进程绑定 34/34（含 shell），两张截图重编码一致。诊断前主组四项计数及 1916 条主组采样的两项 max 均为 0。

主组峰值 480/504 个任务、733011968 字节，辅组峰值 6/8 个任务、7770112 字节。删除前按任务 max、内存 max、oom、oom_kill 顺序，主组 0/0/0/0，辅组 0/0/0/0。回收请求 0 次，部分完成 0 次，日志记录空引用 2 条。入口退出 0，报告 SHA-256 `e7e85bf7ee82b3000bbac94f7784e3f3cb68b78b8734c41fa933a22ec7820124`。容器、卷、BinderFS、私有 cgroup、管道、采样和包装进程已回收，宿主 Unix 队列 512。累计完整 119、集成 109、分阶段 37，连续成功 5/5。

### I13m 至 I13q 同版复核

北京时间 09:54:04–10:17:14，原 NAS 五个独立空白实例，10 个不同容器标识。末轮回收后再次核对 20 项输入、同一包装脚本、镜像与父镜像、报告摘要、两份启动日志、事件和诊断前快照。启动和绑定共 168/168，10 张 PNG 逐块校验通过，重编码逐字节一致，复拍间隔 151.199–153.231 秒。主组 9,878 条采样中两项 max 全为 0，五轮主辅组删除前各四项事件均为 0。读数仅截至各计数文件末次读取，不能覆盖其与删除间的非原子窗口。

首次桌面检查 81–121 秒，不计入卷填充等前置时间。主组最高 497/504 个任务、876.56/1008 MiB，最小任务余量 7。主动回收请求依次为 6、2、0、0、0，每轮仍有两条空引用记录，无法将通过归因于单一参数。回收复核通过。此次归档核验不增加启动次数，累计完整 119、集成 109、分阶段 37。新提交自测连续 5/5，随后进入独立复审。

### PR 12 修复后独立复审

2026-12-29 北京时间，Issue #11，M1-03。基线 `0dfc2493bea712c73760c38c8854d1a96cfd9907`，候选 `e3bb6c12bf483aec63c7c15d8aae73fb677634ac`。累计完整冷启动 119、集成 109、分阶段 37。未新增启动、容器、卷或挂载。主机替身使用临时数据，原 NAS 只读核对 [I13m 至 I13q](#i13m-至-i13q-同版复核)。

| 操作 | 实测结果 | 恢复和限制 |
|---|---|---|
| macOS，旧提交 `eefbb53` 与候选分别重放监督脚本 | 主组健康、主辅组归属查询期间新增四项资源事件，误通过由 12/12 降为 0/12。末次桌面新增未绑定 shell 由通过变为退出 1，正常 2/2 和 3/3 均通过。静态计数和退出码 36/36，服务 11/11 | 无 Docker 实例，原退出码和顺序对照通过 |
| macOS，扩展查询与快照反例 | 两组名称查询期间改变任务或内存事件，96/96 符合预期。两份启动日志和事件组合 72/72 符合预期 | 临时目录已回收。各文件末次读取与删除仍分离 |
| macOS，含锁定 r2 输入的统一 lint、定向与原生验证 | Python 332/335 通过，原库差分、展开表、EGL 完整构建缺私有输入跳过。定向 30/30，Debug 和 sanitizers CTest 各 2/2。两份 C 替身 ASan 与 UBSan 2/2，回收对照 24/24 | 未重编 Linux 静态程序。主机替身没有真实挂载 |
| 原 NAS，复算五份归档 | 首次比对容器摘要误以为主组先输出，首轮在顺序断言中止。核对入口实际先输出辅助组，固定为先辅后主重新比对，五轮通过。20 个输入、镜像和父镜像、10 个不同容器、诊断前与删除前计数、服务与 168/168 次绑定相符 | 只读核对退出、卷、挂载、cgroup、管道及进程回收，宿主 Unix 队列 512 |
| 原 NAS，归档内存对照 | 复算属性、12 停 7 恢复、10 张 PNG 逐字节重编码和 9,878 条采样。逐条去除事件或删除、重复末次启动记录，672/672 被拒绝 | 未写回归档，无新增启动。解锁与持续身份依赖原检查脚本和当轮报告 |
| macOS，测试入口及文档核对 | 根目录按模块运行监督测试，基线 8/8、旧候选 10/10，`e3bb6c1` 导入时报 `ModuleNotFoundError: No module named 'container17'`。按目录发现 13/13。基础 Python 324 项、公开通过 321 项，另有 C++ 2 项。测试矩阵正文少算 3 项 | 两项均不影响正常入口和整机验收，见[两项 P3 主机回归](#两项-p3-主机回归) |
| macOS，应用身份模拟时钟 | 新增绑定等待在第 89 秒通过，第 90、91 秒拒绝。基线和候选在绑定后的进程名查询路径或对应旧路径中，首次未命中后重试在第 90、91 秒仍能发布身份 | 既有边界，与确认桌面的共享 60 秒时限分开。后者五轮均满足 |

独立复审通过，两项旧阻塞已解除。最低余量 7 个任务，每轮两条非致命空引用。没有覆盖联网、持久化、其他宿主、完整应用集或正式控制台。本次独立复审仅覆盖 `e3bb6c1`。

### PR 12 合并核验

2026-12-29 北京时间 10:53:05，负责人确认上述候选后，[PR #12](https://github.com/dx2331lxz/cloudmobile/pull/12) 合入 main，合并提交 `aa9de0d573778019ce8ab146ffd13bda14b9716e` 的文件树与 `e3bb6c1` 一致。[主分支 CI](https://github.com/dx2331lxz/cloudmobile/actions/runs/52436539669) 三项通过，[Issue #11](https://github.com/dx2331lxz/cloudmobile/issues/11) 已完成。M1-03 的连续五轮验收仅覆盖原 NAS 离线裁剪配置，M1-10、M1-11 仍待验收。

## 两项 P3 主机回归

2026-12-29 北京时间，macOS，以 PR #12 合并后的 `aa9de0d` 为基线。仅核对主机测试和既有记录，未访问设备或启动容器。累计完整冷启动 119、集成 109、分阶段 37。

| 项目 | 修复前 | 修复与验证 |
|---|---|---|
| 监督测试导入 | 从仓库根目录按模块运行时，证据测试导入 `container17` 失败。目录发现通过 13/13 | [证据测试](../../aosp/test_nas_evidence.py)按加载方式选择相对或顶层导入。[两种入口](../testing/README.md#公开模式)收集的用例一致，监督测试各 13/13，证据测试各 5/5 |
| 测试矩阵 | 正文将基础 Python 写为 321 项、公开通过 318 项，完整基础合计写为 323 项 | 按发现清单核对 54 行。基础 Python 324 项，公开通过 321 项，3 项需私有输入。含 2 项 C++ 后公开通过 323 项，[完整模式](../testing/README.md#本地完整模式)应通过 326 项。11 项 r2 JVM 差分另计。完整模式未实测 |

使用已核验的 r2 源码运行 `build/venv/bin/python tools/check.py --lint`，含 11 项 JVM 差分的 Python 测试共 335 项，332 项通过，原库差分、展开表和 EGL 完整构建因缺少私有输入跳过。格式和静态分析通过，Debug 与 sanitizers CTest 各 2/2。主机用例使用临时数据，未更改 Android 运行逻辑。

## 启动身份测试跨秒对照

2026-12-29 北京时间，[Issue #14](https://github.com/dx2331lxz/cloudmobile/issues/14)，基线 `61467ea`。macOS arm64，Bash 3.2.57，Python 3.11.9。仅使用合成事件和临时进程记录，临时目录已回收。未访问设备或启动容器，累计完整冷启动 119 次、集成 109 次、分阶段 37 轮。

| 主机对照 | 结果 |
|---|---|
| SystemUI 延迟绑定，预算 2 秒 | 原单测普通运行通过。在内存副本的模拟等待前加入 1.05 秒真实等待，Bash 的 `SECONDS` 从 0 变为 1，模拟等待再加到 2。第二次查询取得绑定后退出 1，未调用 `pidof`。同秒对照写出 `241:8101` |
| [启动测试](../../aosp/test_nas_boot.py)在模拟等待时额外推进 Bash 时钟 | 修复前 SystemUI 和 Launcher3 的跨秒子例均报 `AssertionError: 1 != 0`。让提取的函数和等待替身共用普通变量后，同秒与跨秒均查询两次身份并写出 `241:8101`。真实等待对照也通过 |
| 第 2、3 个模拟秒取得绑定 | 两个应用均在查询进程前拒绝发布身份。在内存副本中将绑定截止条件放宽为 `-le`，两个到期子例检出错误。移除该条件，到期和超时共四个子例检出错误 |

启动模块 12/12 通过。分批恢复替身已有 `unset SECONDS`，无需改动。锁定清单与 `build/venv/bin/python tools/check.py --lint` 通过。Python 335 项中 332 项通过（含 r2 JVM 对照 11 项），原库差分、展开表和 EGL 完整构建因缺少私有输入跳过。Debug 与 sanitizers CTest 各 2/2。[绑定后首次进程查询未命中的重试边界](blockers.md#2026-12-29-冷启动验收时序)另行跟踪。

## 桌面进程查询重试时限

2026-12-29 北京时间，M1-03，[Issue #17](https://github.com/dx2331lxz/cloudmobile/issues/17)。在 macOS arm64、Bash 3.2.57 和 Python 3.11.9 上，用[主机测试](../../aosp/test_nas_boot.py)提取实际函数。每个应用从调用 `remember` 起算 90 秒，模拟事件、查询和等待共用临时时钟。基线 `61467ea` 的原有 12 项测试通过，新增用例在两个应用上共检出 8 次逾期发布。

| SystemUI 和 Launcher3 各自的输入 | [启动脚本](../../aosp/container17/desktop/boot.sh)修复后的结果 |
|---|---|
| 立即命中，或第 88 秒绑定后首次未命中、第 89 秒重试成功 | 分别查询 2、3 次，退出 0，写出 `241:8101` 和换行 |
| 第 89 秒绑定后首次未命中，第 90 或 91 秒醒来 | 只查询 1 次，不再重试 |
| 第 88 秒绑定后首次未命中，第 89 秒重试，第 90 或 91 秒返回 | 共查询 2 次，丢弃迟到的结果，不再复核 |
| 第 90 或 91 秒才取得绑定 | 不查询进程 |

16 个子例全部通过。后三行均退出 1，无身份文件和成功消息。分别移除等待后、成功返回后的检查，各检出 4 个失败子例。分别将严格小于放宽为小于等于，各检出 2 个。初稿 `738095d` 也限制了双 Zygote 与 SystemServer，在各自截止前一秒、到期、超时一秒的 9 组对照中有 6 组偏离基线。限定为有绑定的应用后，9 组均与基线一致。

启动模块 13/13 通过。将本次代码和用例分别与 `ff4eb39`、`21ab6e4` 的测试夹具组合，初次仅替换 Bash 时钟时两份副本各有 12 个子例失败。兼容夹具的独立模拟时钟后，各 13/13 通过。原绑定用例仍为 2 秒。临时进程记录已回收，未访问设备或启动容器。累计完整冷启动 119 次、集成 109 次、分阶段 37 轮。新脚本未做整机复验。

锁定清单、格式与静态分析通过。`build/venv/bin/python tools/check.py --lint` 指定已核验的 r2 源码，336 项 Python 中 333 项通过（含 11 项 JVM 对照），原库差分、展开表和 EGL 完整构建缺少私有输入，跳过 3 项。Debug 和 sanitizers CTest 各 2/2。

## 启动身份审查补测

2026-12-29 北京时间，M1-03，[PR #19](https://github.com/dx2331lxz/cloudmobile/pull/19) 原候选 `c9c7019`。在 macOS arm64、Bash 3.2.57、Python 3.11.9 上，独立审查复现了两个应用首次查询未命中后的主机跨秒误判。合入含 [PR #15](https://github.com/dx2331lxz/cloudmobile/pull/15) 的主线 `c9a76ae` 后，沿用独立模拟时钟。[启动脚本](../../aosp/container17/desktop/boot.sh)与原候选相同。

| [主机测试](../../aosp/test_nas_boot.py) | 结果 |
|---|---|
| 2 秒正例，首次未命中后跨过主机整秒 | 原候选在整秒前约 10 毫秒调用，两个应用均只查询一次就退出 1。隔离时钟后均查询三次，退出 0 并写出 `241:8101`。在等待替身中额外推进 Bash 时钟可重复对照，恢复旧计时方式会检出两个失败子例 |
| 90 秒预算，第 89 秒绑定，首次查询直接命中 | 第 89 秒返回时复核并写出身份。第 90、91 秒返回时均只查询一次，退出 1，无身份文件和成功消息。连同既有场景，两个应用共 22 个子例通过 |
| 双 Zygote 和 SystemServer 首次未命中 | 分别使用 45、45、60 秒预算，在截止前一秒、到期及超时一秒醒来。9 组均按原策略接受成功重试并复核，记录的模拟时间与预期一致 |
| 在内存中单独改变检查条件 | 补测前，扩大时限检查范围或允许首次直接命中迟到均未被检出。补测后，任一新增检查扩大到非桌面进程均检出 6 个失败子例，允许首次直接命中迟到检出 4 个。移除等待后或成功返回后的检查分别检出 4、8 个 |

启动模块 14/14，锁定清单和脚本语法通过。仅使用合成事件和临时进程记录，测试目录已回收。未访问设备或启动容器，累计完整冷启动 119 次、集成 109 次、分阶段 37 轮。新脚本尚未做整机复验。

将补测后的用例放回 `c9a76ae` 的脚本，两个应用共检出 12 次逾期发布。修复版在整秒前约 10 毫秒启动跨秒重试正例，两个应用均通过。临时组合 `21ab6e4` 的测试夹具，启动模块仍为 14/14。指定已核验的 r2 源码运行 `build/venv/bin/python tools/check.py --lint`，Python 共 337 项，334 项通过（含 11 项 JVM 对照），原库差分、展开表和 EGL 完整构建因缺少私有输入跳过。格式、静态分析通过，Debug 与 sanitizers CTest 各 2/2。

## 启动身份断言对照

2026-12-29 北京时间，M1-03，[Issue #16](https://github.com/dx2331lxz/cloudmobile/issues/16)。初次验证以 `ff4eb39` 为基线，沿用独立模拟时钟，用 macOS arm64、Bash 3.2.57 和 Python 3.11.9 对照 SystemUI 与 Launcher3。每次只改内存中提取的一处判断。[启动测试](../../aosp/test_nas_boot.py)补强前检出 0/8 组，补强后检出 8/8 组。

| 输入与单项变异 | 原脚本与变异结果 |
|---|---|
| 绑定 PID 241，连续提供两条 PID 622 样本，移除首次 PID 比对 | 原脚本调用一次 `pidof` 后退出 1。变异版写出 `622:9275`。旧用例只给一条样本，变异版读空退出 2 也能通过 |
| start 与 bound 的用户分别取 1/0、0/1，逐项移除对应的用户检查 | 原脚本首次查询事件后退出 1，未调用 `pidof`。两种变异分别写出 `241:8101`。保留 0/0 正例和 1/1 反例 |
| 仅返回 start，将绑定等待的 `-lt` 改为 `-le` | 预算 2 秒，步长 1 秒。原脚本在第 0、1、2 秒查询，变异版多查询一次。两版均退出 1，未调用 `pidof`，无身份文件 |

初次补测未改启动脚本，启动模块补测前后各 12/12 通过，含同秒、跨秒、到期和超时用例。锁定清单和 `build/venv/bin/python tools/check.py --lint` 通过。Python 共 335 项，332 项通过（含 11 项 r2 JVM 对照），原库差分、展开表和 EGL 完整构建因缺少私有输入跳过。Debug 和 sanitizers CTest 各 2/2。

2026-12-29 北京时间，[PR #18](https://github.com/dx2331lxz/cloudmobile/pull/18) 同步主线 `947d56e`，保留[重试时限修复](#桌面进程查询重试时限)和[补充回归](#启动身份审查补测)。在同一主机环境重放四种变异，主线检出 0/8 组，合入断言后检出 8/8 组。移除 PID、start 用户或 bound 用户检查分别触发 2 个失败子例。放宽轮询条件触发 6 个，只有 start、SystemServer PID 错误和应用名不匹配各占 2 个。

两版使用相同的 [boot.sh](../../aosp/container17/desktop/boot.sh)，未变异时启动模块均通过 14/14。合入断言后，锁定清单、格式和静态分析通过。`build/venv/bin/python tools/check.py --lint` 指定已核验的 r2 源码，Python 337 项中通过 334 项（含 11 项 JVM 对照），仍跳过上述 3 项。Debug 与 sanitizers CTest 各 2/2。

临时测试数据已回收，未访问设备或启动容器。累计完整冷启动 119 次、集成 109 次、分阶段 37 轮。
