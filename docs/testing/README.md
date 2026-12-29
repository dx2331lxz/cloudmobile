# 测试矩阵与验收

[开发指南](../development/README.md)包含工具安装和构建命令。测试结果按运行环境分别报告，不能用主机检查的成功推断应用兼容性。

## 当前分支的主机检查

| 范围 | 公开通过 | 需私有输入 | 覆盖内容 |
|---|---:|---:|---|
| [C++ 主机测试](../../tests/host/) | 2 | 0 | SDK 下载清单格式、组件与缓存唯一性 |
| [控制台](../../tests/test_console.py) | 4 | 0 | 设备状态、分辨率覆盖、跨域与非法输入，模拟 ADB |
| [仓库](../../tests/test_repository.py) | 4 | 0 | 忽略文件、脚本语法、文档路径与 Compose 默认隔离 |
| [知识检索](../../tests/test_knowledge.py) | 7 | 0 | 状态隔离、摘要变更、重复记录与字段、私有来源拦截、路径边界和实际检索 |
| [协作流程](../../tests/test_agent_workflows.py) | 2 | 0 | 技能目录和入口、Issue 表单中的决策等级与测试等级 |
| [AOSP](../../aosp/test_verify.py) | 14 | 0 | 锁定清单、异常导出、Cuttlefish 与独立容器产品的启动属性和指纹，容器 vendor 日期须匹配平台，动画须正常退出，拒绝重复必需属性 |
| [容器归档](../../aosp/test_link_metadata.py) | 6 | 0 | 硬链接文件能力、符号链接模式、Android 配置目录、ProtoLog 单项修订和异常路径 |
| [容器 APEX](../../aosp/test_apex.py) | 3 | 0 | 分区与版本映射、重复和非法条目、缺少必需模块时拒绝发布清单 |
| [容器启动配置](../../aosp/test_diagnostic_rc.py) | 11 | 0 | logd、odsign、离线触发、双 Zygote 调度和默认挂载视图、SYS_ADMIN 范围、lmkd 与 SurfaceFlinger 能力差分、进程日志隔离和开关匹配 |
| [Zygote 进程证据](../../aosp/test_zygote_scope.py) | 4 | 0 | PID、优先级、cgroup 和运行库映射，含错误身份、错误摘要、超时及进程退出 |
| [平台服务名](../../aosp/test_platform_services.py) | 1 | 0 | 带缩进的名称、排除项、重复项、非法映射及未知清单 |
| [电源和安装配置](../../aosp/test_power_install.py) | 4 | 0 | 服务声明、目录与模式、输入摘要及 APEX 错误包清单 |
| [离屏绘图](../../aosp/test_render.py) | 3 | 0 | 两帧像素、顺序、通道和长度，真实 ANGLE 和 SwiftShader 报告及开机前后合成器探针分派 |
| [合成器与共享缓冲区](../../aosp/test_composer.py) | 4 | 0 | vendor 变体和输入摘要、进程和缓冲区身份、读写次序、解锁及负对照缺失 |
| [联合系统服务](../../aosp/test_joint_display.py) | 9 | 0 | 联合模式、单属性差分、Health RC、用户目录、输入能力、原进程主线程上的窗口、ProtoLog 与平台开关验收 |
| [平台开关初始化](../../aosp/test_aconfig.py) | 2 | 0 | 仅选原版单次服务、只读四分区输入和临时开关存储的正反例 |
| [挂载视图验收](../../aosp/test_mount_views.py) | 2 | 0 | 使用合成记录核对命名空间、能力、同路径标记和反例。主机测试不创建命名空间或挂载 |
| [容器软件 KeyMint](../../aosp/test_keymint.py) | 2 | 0 | 冻结版本与实例名、额外或缺失的 HAL、四个分区及 APEX 中的身份冲突 |
| [容器模块信息](../../aosp/test_module_inventory.py) | 2 | 0 | r2 DER 向量、整数边界、重复、缺失和活动清单不一致 |
| [容器 vendor 日期](../../aosp/test_vendor_patch.py) | 3 | 0 | 单行覆盖，拒绝其他产品、额外属性变化和不匹配的补丁日期 |
| [vold 维护调用](../../aosp/test_vold.py) | 2 | 0 | 核对调用者 PID、UID、KeyMint 执行和成功响应，拒绝缺失、重复、乱序和错误日志 |
| [Binder 接口识别](../../aosp/test_metadata.py) | 8 | 0 | 核对同版 AIDL 客户端、子对象权限、单向事务、原版 odsign 调用顺序和拒绝结果，区分通信故障与授权拒绝 |
| [美团](../../nativebridge/compat/meituan/test_sha256.py) | 4 | 2 | 算法、ABI、重定位和输入校验。完整模式增加原库对照、回溯表和补丁产物检查 |
| [淘宝](../../nativebridge/compat/taobao/test_egl.py) | 2 | 1 | 代理查址和输入校验。完整模式增加原库构建校验 |
| [容器镜像](../../aosp/test_container_image.py) | 3 | 0 | 分区属性文件、init 架构、路径和 Docker 导出对比 |
| [早期启动诊断](../../aosp/test_init_diagnostic.py) | 8 | 0 | 随机化参数只读预检、就绪探针、容器早退、OOM、首条致命错误、异常文件和清理失败 |
| [测试副本回收](../../aosp/test_container_cleanup.py) | 3 | 0 | 模拟 Docker，核对四个脚本在继承环境、提前退出、镜像构建和容器创建失败时的清理范围 |
| [ART 服务](../../aosp/test_artd.py) | 3 | 0 | 服务能力差分、首次优化计划和结果、错误与时序 |
| [离线网络监听](../../aosp/test_netd_listener.py) | 6 | 0 | 监听生命周期、调用身份、服务发布和原进程进度。离线 DNS 构建单独验证网络栈登记及 `isAlive` 的系统、网络栈 UID 条件 |
| [离线 DNS 原型](../../aosp/test_offline_dns.py) | 8 | 0 | 独立构建、链接筛选、原版输入、旧策略、发布身份、Unix 套接字、稳定接口及反例 |
| [网络统计版本与进度](../../aosp/test_netbpf_version.py) | 3 | 0 | 原版版本首行、内存表共享、统计服务注册及后续阶段 |
| [离线 CLAT](../../aosp/test_clat.py) | 2 | 0 | 原始诊断、不可用接口注册与库映射观察 |
| [离线内存表](../../aosp/test_offline_maps.py) | 7 | 0 | 工厂调用、输入摘要、非目标路径及链接拒绝 |
| [NAS 离线组件](../../aosp/test_nas_offline.py) | 28 | 0 | 联合模式、Binder 查询与真实服务归属、断网、软件音频、APEX、用户初始化、堆配置、PSI 与小部件声明 |
| [NAS 备用闹钟](../../aosp/test_nas_alarm.py) | 4 | 0 | Handler 分发与驱动状态读取边界、接收端与进程身份 |
| [NAS 内存统计](../../aosp/test_nas_vmap.py) | 3 | 0 | VMAP_STACK 与 GPU 读取分支、原始输入和错误路径 |
| [NAS 用户目录](../../aosp/test_nas_vold.py) | 3 | 0 | 用户 0 路径、APEX 清单与运行环境反例 |
| [NAS 桌面数据](../../aosp/test_nas_installd.py) | 3 | 0 | 标签预读、ENOENT 与 ENODATA、包名、身份和目录属主 |
| [NAS 输入法与审计](../../aosp/test_nas_ime.py) | 2 | 0 | 实时包身份、目录属主、服务发布、查询边界与四种编译配置下的调用方审计 |
| [NAS 已知图层](../../aosp/test_nas_layer.py) | 7 | 0 | 原始截屏格式、双色图层坐标、全帧比对、单像素错误和移除后恢复 |
| [NAS DropBox](../../aosp/test_nas_dropbox.py) | 9 | 0 | 早期错误上报、系统进程身份、合并修剪、应用崩溃报告排队、异步执行与失败传播。Android 运行态单独验收 |
| [NAS 快捷方式位图等待](../../aosp/test_nas_shortcut_wait.py) | 3 | 0 | 源码摘要、变换边界和输出隔离。保留排入位图后的原有等待与中断处理 |
| [NAS 应用存储](../../aosp/test_nas_app_storage.py) | 6 | 0 | MediaProvider 所需的父目录、私有临时卷、权限和初始化次序 |
| [NAS 应用绑定](../../aosp/test_nas_boot_bind.py) | 20 | 0 | 相册选择器和 shell 仅查 activity、独立媒体包仅查 activity 与 permission_checker、已发布服务、完整包组、提供者与网络栈查询、目录属主、名单解析、拒绝反例、审计与离线 stats 按需启动边界 |
| [NAS 网络管理就绪](../../aosp/test_nas_network_ready.py) | 2 | 0 | 仅处理启动时默认防火墙拒绝，核对源码和差分生成 |
| [NAS 离线配置](../../aosp/test_nas_profile.py) | 5 | 0 | 对照分阶段和集成实例的选项，核验为辅助容器预留的额度，拒绝错误的 CPU 列表、额外参数和部分输出 |
| [集成镜像桌面](../../aosp/test_nas_desktop.py) | 14 | 0 | 只读核对启动、单一进程、用户 0、设备解锁、亮屏、应用和真实窗口。区分唤醒前、上滑前和桌面，拒绝过渡状态、冲突及查询失败 |
| [桌面唤醒与回执](../../aosp/test_nas_welcome.py) | 28 | 0 | 两端脚本共用模拟时钟，运行真实余量循环、逐包回读、stat 字段解析和窗口检查。覆盖总时限、进程复用、熄屏重唤醒、请求期间界面变化、确认时效、错序、失败回执、最多三次及桌面零上滑 |
| [启动身份与分批恢复](../../aosp/test_nas_boot.py) | 14 | 0 | 原 SystemServer 的应用启动与绑定、首次命中和重试的返回时限、模拟等待跨秒、双 Zygote 与 SystemServer 的重试边界、回收程序的启动与退出顺序、广播并发上限、前台堆增长与回读、Launcher3 前台信号、两批启用顺序、首批时限与第二批剩余时间、启用前余量变化、原进程复核、启停回读、末包后触限、首次有效进程、PID 复用或替换、属性读取失败与空值 |
| [冷启动内存回收](../../aosp/test_nas_boot_cache.py) | 1 | 0 | 私有组身份、限额与计数读取、触发边界、部分回收、写入异常和次数上限。主机以替身模拟挂载 |
| [双 Zygote 页策略](../../aosp/test_nas_zygote_pages.py) | 1 | 0 | 启动参数、设置与回读错误、原位执行的参数转发 |
| [启动记录与截图](../../aosp/test_nas_evidence.py) | 5 | 0 | 逐 PID 绑定事件和重复启动、启动日志与五个进程身份一致，拒绝黑屏、截断和错误格式，核对像素无损 |
| [前台运行与停止](../../aosp/test_nas_supervisor.py) | 13 | 0 | 主辅资源计数缺失、重复和触限，归属和健康查询期间新增事件、诊断前后计数及退出码、末次桌面与启动日志的进程集合及绑定，模拟组装中断、宿主或容器命名空间及文件身份查询失败、主 cgroup 消失前最后一次完整采样、最后时刻容器退出、资源删除失败、回收顺序及容器退出码 |
| [容器存活](../../aosp/test_nas_live.py) | 6 | 0 | 五进程 PID 与启动时刻、动画重启、ADB、任务和内存事件。正常休眠和切换应用时后台存活检查仍可通过 |
| **基础合计** | **325** | **3** | 323 项 Python 与 2 项 C++ 公开用例。基础 Python 共 326 项，其中 3 项依赖私有库。sanitizers 重复执行同样的 2 项 C++ 用例。另计 11 项 r2 JVM 差分 |

另有 [5 项 Rust 用户初始化状态测试](../../aosp/container17/diagnostic/nas/README.md#用户-0-首次初始化)和 1 项指定 `CM17_INSTALLD_R2_ROOT` 后运行的 installd 源码差分，2026-12-16 独立通过，未计入表中合计。

快捷方式位图等待另有[独立 r2 JVM 对照](../container17/progress.md#2026-12-17--m1-03-服务就绪与应用绑定)。原版和候选各通过 12 项行为测试，未计入公开合计。Android 安装态和任务余量单列验收。

2026-12-28 的 [M1-03 启动时限回归](../container17/progress.md#i12r-共享截止时间)中，启动与唤醒 37/37。两端在同一时钟下拒绝超时启包和超时 home，保留第 59 秒成功路径。原套件漏过的第二批 600 秒、漏媒体回读、设置后未复核进程、误读 stat 启动时刻四类改动均被检出。锁定清单与 lint 通过，323 项 Python 中 320 项通过，3 项缺私有输入跳过，Debug 与 sanitizers CTest 各 2/2。

[NAS 整机复验](../container17/progress.md#i12s-整机复验)使用同一修复镜像的两份独立空白数据。I12r 在首批恢复前触发一次任务限额。I12s 提前结束可选 PSS 采样，第 113、265、266 秒桌面检查通过，复拍间隔 150.807 秒。38/38 绑定、服务、媒体集合 MIME、零限额、零 OOM 和回收通过。主峰值 504/504。整机覆盖正常启动。[主机对照](../container17/progress.md#交付前主机对照)另测六组余量恢复边界和四个有效截止值，测试变更待独立复核。

2026-12-28 的 [M1-03 I12q 复验](../container17/progress.md#i12q-启动顺序复验)确认镜像内四份桌面脚本与当时工作区一致。旧顺序在 Launcher3 前台确认超时时已启用 7 包，新顺序只启用 5 包。启动与唤醒 29/29，旧顺序及四项模拟缺陷均被检出。lint 通过，含 r2 差分的 Python 315 项中 312 项通过、3 项缺私有输入跳过，Debug 与 sanitizers CTest 各 2/2。NAS 同镜像新空白副本在 102、254、255 秒通过检查，复拍间隔 150.839 秒，37/37 绑定。与 I12p 相比只少一次 DeviceLockController 启动。集合 MIME、服务、主辅零限额、零 OOM 和回收通过。[独立测试](../container17/progress.md#启动时限与测试复核)已核实两轮证据并发现启动超时问题。

2026-12-28 的 [M1-03 I12p 整机自测](../container17/progress.md#i12p-同轮验收)在 I12k 私有延迟启用配置上只替换 Zygote 所在的 64 位运行库与服务管理器。I12o 反例检出 shell 未绑定，I12p 的 31 个进程名与 I12o 一致，38 次启动按原 SystemServer、PID、进程名和次数全部匹配。shell 的 activity 查询获准，原生 capset 错误为 0。93、245、246 秒三次检查、150.807 秒复拍、服务、解锁、精确集合 MIME、主辅零限额、零 OOM 与回收同轮通过。仅验证本次裁剪副本。

本轮主机离线与绑定测试 48/48，lint 通过，Python 311 项通过、3 项缺私有输入跳过，Debug 和 sanitizers CTest 各 2/2。未覆盖独立验证、审查、正式控制台及同镜像重复验收。

2026-12-28 的 [M1-03 进程内存对照](../container17/progress.md#2026-12-28--issue-8-启动早期内存构成采样)使用三个独立空白断网副本和同一 I12k 镜像。均通过五进程、桌面复拍、服务与网络、媒体双进程绑定、UID 1000 集合 MIME 和回收。每轮仅 shell 未绑定。进程记录按容器内 UID 0 读取，要求 PID 和启动时刻不变且 PSS 分类完整。

| 轮次 | 桌面检查秒数 | 进程采样组 / 有效记录 | 主内存 max | 绑定 / 启动 | 覆盖限制 |
|---|---|---:|---:|---:|---|
| [I12m](../container17/progress.md#i12m-进程采样与限额时序) | 102、254、255 | 56 / 169 | 933 | 36 / 37 | 首次五进程组晚于触限，进程 I/O 数据不完整 |
| [I12n](../container17/progress.md#i12n-批量读取与启动阶段对照) | 82、243、244 | 184 / 762 | 187 | 35 / 36 | 进程采样止于首包恢复，查询窗口内 max 增加 173 |
| [I12o](../container17/progress.md#i12o-延长到常规包恢复) | 120、271、273 | 225 / 943 | 0 | 38 / 39 | 资源与 MIME 同轮通过，高任务数时跳过 208 次进程读取，未验证重复稳定性 |

三轮主辅任务限额、OOM、OOM kill 和组 kill 均为 0。仅 I12o 主辅内存限额也为 0。工作区主机 lint 和两套 CTest 通过。私有镜像未包含工作区另有的 shell 与 Zygote 修改，独立会话测试和审查待核验。

2026-12-28 的 [M1-03 媒体包延迟启用](../container17/progress.md#2026-12-28--issue-8-延迟启用媒体包)补录 I12i、I12j 原顺序对照，私有候选以 I12k 实测。I12k 的三次桌面检查、150.806 秒复拍、原五进程身份、媒体与选择器绑定及精确集合 MIME 通过。内存 max 在查询前后及结束时均为 1260，零限额验收失败，shell 未绑定。随后 I12l 在同一镜像和配额下完成阶段化 cgroup 构成采样，180、336、338 秒完成桌面检查，复拍间隔 150.960 秒，主峰值 496 个任务，最终内存 max 为 9309。首次非零事件前 `file` 约 664 MiB、`anon` 约 308 MiB、`shmem` 约 56 MiB、`kernel` 约 28 MiB。I12l 的自定义 MIME 探针因包装目录遗漏 `image.id` 退出 1，未覆盖 MIME 验收。工作区主机用例与私有候选整机验证分开计，未做独立会话验证。

2026-12-28 的 [M1-03 集合 MIME 对照](../container17/progress.md#2026-12-28--issue-8-媒体集合类型对照)在 I11w 的原生查询测试中复现拒绝。工作区绑定 20/20 通过。另用 I12f 的实际构建输入运行适用的 19 项，并单验 UID 2000 仍不能直接查询 activity 和 permission_checker。I12e 和 I12g 分别使用独立空白断网副本，UID 1000 只查 `content://media/internal/images/media` 的类型。两次命令均退出 0，旧策略报空指针且探针退出 3，媒体策略返回唯一的 `Result: vnd.android.cursor.dir/image`，审计匹配且探针退出 0。I12h 更换空白实例后再次通过，查询前后内存 max 均为 805。三轮内存 max 分别为 769、558、805，均未满足零限额条件。主机锁定清单、lint（303 项基础 Python 加 11 项 r2 JVM 差分，共 311 项通过、3 项私有输入跳过）、Debug 与 sanitizers CTest 各 2/2 通过。未做独立会话验证。

2026-12-26 的 [I11w 至 I12d 主机与运行复核](../container17/progress.md#2026-12-26--issue-8-mime-独立调用方复验)使用 JDK 17、项目 LLVM 和同版 r2 网络管理源码。I11w 的应用绑定 19 项通过，镜像增量构建与回读通过。I11x 因 `memory.events max=380` 不计入零限额验收。I11y 桌面复拍、相册选择器绑定和独立媒体模块绑定通过。I12d 以新空白目录完成桌面检查和 UID 1000/2000 调用方隔离。UID 1000 的包组与服务审计通过，但集合 MIME 查询在服务端 `PermissionCheckerManager` 空对象处失败。UID 2000 的 activity 审计被拒绝。I12d 因 `memory.events max=308` 不计入零内存限额验收。

2026-12-25 的 [I11s 主机检查](../container17/progress.md#2026-12-25--issue-8-提供者查询与报告复核)使用 JDK 17、LLVM 和已核实的 r2 网络管理源码。Python 305 项中 302 项通过、3 项因缺少私有输入跳过，Debug CTest 2 项通过。I11r 相同原生代码的 sanitizers CTest 2 项通过。真实桌面复拍失败，单列在实验台账。

2026-12-20 的 I11o 主机检查：指定 JDK 17、项目 LLVM 与已核实的 r2 网络管理源码后，Python 299 项中 296 项通过，3 项缺私有应用库跳过；Debug 和 sanitizers 各 2 项 CTest 通过。同轮更新了 `app_queries.h` 的单包名单、UID 1027/2000 身份和 `uri_grants`/`device_lock`/`device_policy` 查询；`test_nas_boot_bind.py` 15 项通过，并新增这三项服务的已发布正例、未发布拒绝和未知包拒绝断言。`offline_dns.py` 的 `bindingQuery` 已与 I11m 构建脚本对齐。UID 1027/2000 的单包条目只在 `app_queries.h` 中，I11o 实际运行的 UID 门未路由这两项。整机结果见[进度台账](../container17/progress.md#2026-12-20--m1-03-服务就绪与离线桌面验收)。

### 公开模式

```bash
build/venv/bin/python tools/check.py --lint
```

公开模式忽略两个私有应用库环境变量。基础 Python 检查共 326 项，其中 323 项通过，3 项依赖私有输入跳过。用 `CM17_NETWORK_READY_SOURCE` 指定已核实的 Android 17 r2 原始 `NetworkManagementService.java` 后，另执行[网络管理就绪的 11 项 JVM 差分检查](../../aosp/test_nas_network_ready_runtime.py)。未提供 r2 源码时，允许 JVM 对照整组跳过。指定路径错误、摘要不匹配或源码已就绪但 JDK 不可用时，检查失败。Python 优化模式会关闭现有的 ABI 断言，入口会拒绝这种运行方式。

修改监督测试或共用的证据数据后，在仓库根目录用两种入口运行[监督测试](../../aosp/test_nas_supervisor.py)。两次应收集并通过同一组用例，数量与表中「前台运行与停止」一行一致，基础合计只计一次。

```bash
build/venv/bin/python -B -m unittest -v aosp.test_nas_supervisor
build/venv/bin/python -B -m unittest discover -s aosp -p 'test_nas_supervisor.py' -v
```

### 本地完整模式

只使用已授权且已核实来源的文件。示例路径应指向本地已有的原始输入。该命令在本机临时目录构建和测试，不安装补丁。

```bash
MEITUAN_ORIGINAL_LIBRARY="$PWD/results/meituan/input.so" \
EGL_PROXY_ORIGINAL="$PWD/results/taobao-egl/original.so" \
build/venv/bin/python tools/check.py --private --lint
```

完整模式要求两个应用库输入都存在，基础合计的 328 项用例均应通过，其中 Python 326 项、C++ 2 项。可另行启用 r2 源码差分。原库与构建产物按模块内的固定摘要检查。私有输入不得上传到 GitHub 或作为公开 CI 的缓存与产物。

## 持续集成与人工验收

[CI](../../.github/workflows/ci.yml)在面向 main 的 PR、main 更新、版本标签和手动触发时运行。三项作业分别覆盖公开检查与 Compose 配置、GCC 调试构建、Clang 的 ASan 和 UBSan 构建。CI 使用 GitHub 托管主机，仅解析 Compose 配置，不拉取 Android 镜像或启动实例。

| 额外范围 | 何时执行 | 通过条件 |
|---|---|---|
| AOSP 参考系统 | 构建清单、工具链或产品变化 | 两个独立工作区完成构建和启动，核对清单、指纹和摘要 |
| [Android 17 独立容器](../../aosp/container17/README.md) | 产品、打包或启动适配变化 | 分别核对分区与 Docker 导出、APEX 清单、真实开机属性和 PID 1、无 KVM、Binder 正反例、有效显示。单独验证数据持久性与实例隔离 |
| [Binder 跨进程对照](../../aosp/container17/README.md#binder-跨进程对照) | 上下文管理器注册、宿主 Binder 或服务授权变化 | 在独立 binderfs 上分别验证带安全上下文的 EXT、无标志 EXT 和传统方式。区分驱动往返、AIDL 事务、UID 0 允许、UID 2000 拒绝和真实 Android 启动。2026-12-15 两轮实测仅带上下文组发生事务失败 |
| [第六次冷启动](../../aosp/container17/README.md#第六次冷启动) | 将无标志 EXT 接入调试版 servicemanager | 2026-12-15 实测 manager 的 UID 正反例通过。真实 vold 在第二个接口注册阶段失败，完整开机、Zygote、system_server 与显示未通过，不能以 PID 1 退出码 0 判定成功 |
| [第七次冷启动](../../aosp/container17/README.md#第七次冷启动) | vold 双接口授权或 logd 配置变化 | 2026-12-15 实测两个服务名均有 UID 0 注册、查询授权与 found 结果，shell 负例通过。logd 自行上报 ready，main 日志标记往返通过。keystore2 多次崩溃导致提前退出，未完成开机及显示验收 |
| [软件 KeyMint 独立对照](../../aosp/container17/README.md#软件-keymint-独立对照) | 调整软件 HAL、VINTF 或注册权限 | 2026-12-15 无默认 HAL 时复现首次 panic，独立 HAL 及配对组完成注册、两次查询与原 PID 检查。未验证应用密钥生命周期或硬件证明 |
| [第八次冷启动](../../aosp/container17/README.md#第八次冷启动) | 接入隔离软件 KeyMint | 2026-12-15 实际读取 KeyMint 硬件信息，keystore2 未再崩溃。维护接口描述为空，earlyBootEnded 未成功。APEX 模块信息未上报，180 秒后超时。最终验收要求接口可调用、模块真实上报及原有开机和显示条件成立 |
| [普通 Binder 对象](../../aosp/container17/README.md#普通-binder-对象对照) | 改动对象 SID 请求或管理器 | 同一进程双对象，交换名称和转交路径，核对描述、随机回显、真实 UID/PID、未授权查询。2026-12-15 请求 SID 的组复现 12 次事务失败，另一组 12 次成功 |
| [离线维护接口](../../aosp/container17/README.md#离线维护接口独立验证) | 调整维护接口、模块提交或 StrongBox 路径 | 原版与无开关对照，真实 KeyMint 收到调用，UID 负例、启动级别、DER 一致性和属性写入顺序均符合预期。清单变动须拒绝。服务测试不覆盖 vold 调用链、硬件保护、其他四个 SID 对象或完整开机 |
| [原版 vold 独立验证](../../aosp/container17/README.md#原版-vold-独立验证) | 调整早期维护调用、vold 或 SID 请求 | 使用系统 UID 的原版 vdc，核对调用方确为 vold 和 KeyMint 的响应。2026-12-15 离线组两次完成，原版及无开关组均复现退出 0 但调用失败。另四个 SID 对象仍失败，不计入开机通过 |
| [子对象与 odsign](../../aosp/container17/README.md#安全级别子对象与原版-odsign) | 调整 Binder 查询、密钥业务限制或 odsign 声明 | 2026-12-15 三轮真实子对象对照通过。原版 odsign 的读取和生成请求被明确拒绝，验证结果 0。显式空能力组两个等待均解除。原版 RC 对照要求在执行前复现 SYS_NICE 失败 |
| [第九次冷启动](../../aosp/container17/README.md#第九次冷启动) | 接入离线维护、私有库、日期覆盖及 odsign 空能力 | 2026-12-15 真实模块提交、维护调用和密钥等待通过，bpfloader 设置锁定内存上限失败，触发退出。未确认该轮签名验证结果 |
| [第十次冷启动](../../aosp/container17/README.md#第十次冷启动) | 无网络环境隔离 BPF 触发并使用默认 Zygote 优先级 | 2026-12-15 原触发与默认优先级对照通过，三份 RC 摘要匹配。签名验证失败，双 Zygote 均被拉起后退出。lmkd 连续失败触发关机。未获得 system_server、有效显示或完整开机证据 |
| [四服务独立验证](../../aosp/container17/README.md#第十次后的四服务独立验证) | 调整服务能力、调度、挂载或图形配置 | 2026-12-15 核对原程序、PID 和五组能力。lmkd 与 SurfaceFlinger 进入原版程序，分别在 PSI 打开和 EGL 加载失败。主 Zygote 同样在 EGL 中止，次 Zygote 在 unshare 失败。七次服务验收均未通过，未计为新的完整冷启动 |
| [图形预加载与内存监控对照](../../aosp/container17/README.md#图形预加载与内存监控对照) | 改变图形预加载、压力监控或只读客户端 | 2026-12-15 主 Zygote 越过图形预加载后在 unshare 失败。延迟监控的 lmkd 同一 PID 两次响应只读查询。报文正反例和 Linux ASan/UBSan 自测通过。未覆盖开机后 PSI、真实回收或显示 |
| [Zygote 挂载隔离](../../aosp/container17/README.md#zygote-挂载隔离与-redroid-对照) | 变更用户映射、挂载隔离或容器运行方案 | 2026-12-15 一次独立 Linux 实验在 UID 映射时返回 EPERM，AppArmor 有能力拒绝记录。未进入双进程可见性测试，无残留。Android 未启动 |
| [Docker 双 Zygote](../../aosp/container17/README.md#docker-双-zygote-验证) | 变更临时容器能力、存储或 Zygote 客户端 | 2026-12-15 挂载空间和 PID、ABI 查询通过。P5 在设置优先级时退出。后续 P9、P10、P11 同一轮内原进程间隔至少八秒均再次应答 |
| [容器 cgroup v2](../../aosp/container17/README.md#cgroup-v2-独立对照) | 变更容器委托、进程分组或资源限制 | 2026-12-15 直接挂载失败。临时挂载方式通过错误身份拒绝、只读根、真实子进程归属、外层限额和回收验证。可选 memory 控制器启用仍有警告 |
| [离线调试版运行库](../../aosp/container17/README.md#离线调试版运行库) | 变更 Zygote 标签处理、运行库构建或映射核验 | 2026-12-15 条件合成正反例、64 位增量链接与四项实际库映射通过。无 Android SELinux 域隔离 |
| [优先级与平台服务](../../aosp/container17/README.md#优先级和服务清单) | 变更限额、共享内存或服务注册策略 | 2026-12-15 无能力进程的默认、22、40 三组对照通过。P9 实测 main 为 -2、使用 memfd，284 个名称及错误 UID 和近似名称用例通过 |
| [只读 APEX](../../aosp/container17/README.md#只读-apex-查询) | 变更包清单或 Binder 读写路径 | 2026-12-15 P10、P11 的 SystemServer 实际查询 40 个模块。两种查询比对和越权拒绝通过，未验证在线更新 |
| [电源和安装服务](../../aosp/container17/README.md#电源和安装服务) | 变更服务配置、权限或显示启动依赖 | 2026-12-15 P11 两次采样相隔约 13.44 秒，原进程的四个接口均通过 ping 和描述符检查。SystemServer 等待 SurfaceFlingerAIDL。未测试安装、休眠、显示或完整冷启动 |
| [CPU 离屏绘图](../../aosp/container17/README.md#cpu-离屏绘图) | 变更驱动、ANGLE 开关或读回探针 | 2026-12-15 G3 缺驱动对照通过，G6、G7、H1、B2 两帧 598 个像素匹配。G7 原版 SurfaceFlinger 在获取合成器时退出 |
| [合成器与图形缓冲区](../../aosp/container17/README.md#合成器与图形缓冲区) | 变更图形 HAL、服务授权、VKMS 或设备映射 | 2026-12-15 H1 缺 mapper，B1 被旧探针拒绝，B2 跨进程双向读写、占位屏枚举和 SurfaceFlinger 双接口通过。观察 8.18 秒，无重启。上电失败，未验证实际画面、SystemServer 联合启动或开机。两轮均卸载了本次加载的 VKMS |
| [系统服务与图形联合验证](../../aosp/container17/README.md#系统服务与图形联合验证) | 改变服务、平台开关、挂载、输入能力或镜像配置链接 | 2026-12-15 J9 越过 EventHub，J10 修订 ProtoLog 路径，J11 核对 24 个平台开关文件。J12 截图仍全黑。J13 至 J15 原始 SystemServer 均中止，主 Zygote 重启，无新截图 |
| [首次软件包优化](../../aosp/container17/README.md#首次软件包优化) | 改动 ART 服务能力、APEX、副本挂载或结果解析 | 2026-12-15 单文件挂载被拒，独立副本两次 isAlive 通过。J12 至 J14 各有 114 个包、115 条结果，90 条跳过。前两轮各执行 25 条，J14 执行 24 条，另有 1 条失败。产物定位错误依次为 176、178、178 次，三轮均未通过。J15 的 114 个计划包中仅 113 个有结果，仍有 178 次错误 |
| [离线网络事件监听](../../aosp/container17/README.md#离线网络事件监听) | 改动 INetd、调用身份、原版对象链接或启动时序 | 2026-12-15 独立模式拒绝 109 项业务方法，重复登记后死亡清理通过。J13 至 J15 原始 SystemServer 均登记并发布 network_management。12-17 主机模拟验证离线 DNS 构建的 `isAlive` 与其余 108 项业务拒绝，独立模式仍拒绝 109 项。I10l 的真实 Framework dump 输出存活状态，末次存活及候选的真实拒绝矩阵待复验 |
| [网络统计初始化](../../aosp/container17/README.md#j14-的版本恢复与-clat-校验) | 改动精简 init、版本输入、网络库或服务进度判据 | 2026-12-15 J13 缺少版本文件。J14 原版首行只读校验、UID 1000 读取和原版库映射通过。CLAT 校验中止，未注册 netstats，未进入网络策略。缺失、错误版本、附加指令及错误进程等主机负例通过 |
| [离线 CLAT 与网络统计](../../aosp/container17/README.md#j15-的离线-clat-与网络统计) | 改动 CLAT、调试库构建和覆盖、映射采样或 BPF 依赖 | 2026-12-15 J15 主机 64 组条件和 11 次模拟调用通过。容器保留 47 条诊断，注册不可用接口后因缺少配置表退出。netstats 未注册，动态库映射未采到。观察器提前启动仅经主机测试 |
| [离线内存表](../../aosp/container17/README.md#j16-的离线内存表) | 改动服务端工厂、诊断 JAR、表共享或网络统计进度判据 | 2026-12-15 独立 JVM 验证 12 组初始化、两组故障注入、19 处调用与 17 张表。诊断 JAR 的 DEX 调用分布和临时 APEX 差分通过 |
| [J16 迁移验证](../../aosp/container17/README.md#j16-迁移验证) | 改动早期诊断、宿主条件或容器资源上限 | 2026-12-15 首轮 init 随机化校验失败。临时满足 32/16 后越过该点。512 限额组原进程打开 16 张表并复用 cookie 表，netstats 注册后进入网络策略，因缺少 dnsresolver 退出。未确认服务最终归属、持续存活、ART 或画面，PID 限额仍有触发 |
| [J16 离线 DNS 原型](../../aosp/container17/README.md#j16-离线-dns-原型) | 改动解析器、离线回调、代理套接字或服务注册策略 | 2026-12-16 [首次独立容器](../../aosp/container17/README.md#离线-dns-首次独立容器验证)注册 netd 后收到 SIGABRT，未发布 dnsresolver。[代理构造回归](../../aosp/container17/README.md#dns-代理构造回归)在两台主机核验 r2 原生初始化、32 组回调、监听和发布故障及 9 组开表错误的负 errno 与中止。实际失败点、客户端身份、持续存活和联合启动仍未验证 |
| [离线 DNS 专用库](../../aosp/container17/README.md#离线-dns-专用库对照) | 改动专用库构建、错误范围、进程判别或代理命令回复 | 2026-12-16 原版模块与封存库摘要一致，诊断库独立重链。macOS 与 Linux 对照九组已知错误、五个命令体、拒绝回复与写失败、24 组异常、18 组错误身份和六组变化的错误码。实际加载、代理收发和 Binder 发布未验收 |
| [NAS 离线联合测试](../../aosp/container17/diagnostic/nas/README.md) | 变更软件显示、DNS 助手、监听条件、媒体路由、功能声明或私有 cgroup | 2026-12-16 J17c 的三帧动态标志、网络服务归属与 ART 严格检查通过。J19a 完成软件音频初始化，PSI2 验证 lmkd 监控私有 system 子组。未测真实联网、音频播放和内存压力 |
| [NAS 集成桌面](../../aosp/container17/desktop/README.md) | 改入口、系统文件、镜像参数、健康与回收 | [I9a、I9b](../container17/progress.md#nas-离线集成镜像) 全新临时数据自动开机和进入桌面。确认五个进程的启动来源、PID 与启动时刻、动画、用户、亮屏与前台焦点、相隔至少 150 秒的两张非黑截图、Docker 健康、资源事件和回收。I9a 至 I9c 分别核对两个容器的配额与峰值，三轮主实例均有内存限额事件，无任务限额、OOM 或 kill。I9c 另通过普通启动和 Ctrl+C 回收。仅覆盖现有 NAS |
| [NAS 用户与应用启动](../../aosp/container17/diagnostic/nas/README.md#j46a-亮屏与桌面) | 变更 Gatekeeper、用户目录、应用隔离、Binder 查询或闹钟分发 | 2026-12-16 J46a 分阶段退出 0。双路实收，阶段 1000、APEX 通知、用户 0 解锁和两次闹钟状态读取正常。原系统进程、双 Zygote、SystemUI 和 Launcher3 同轮身份一致，匹配两张桌面截图。未测文件级加密、持久化、完整冷启动与控制台交互 |
| [备用闹钟对照](../../aosp/container17/diagnostic/compare_nas_alarm.py) | 变更备用 Handler、内核状态查询与探针 | JDK 17 从锁定的 r2 源文件抽取两版方法。原版纯监听器触发空指针。修改后投递顺序、取消、失效监听器、服务、广播、空批和再次调度通过。无驱动时不读内核，有驱动的替身调用顺序与输出一致。未测休眠与真实唤醒 |
| 模拟器与 JNI | SDK、运行时或探针变化 | 核对版本和 ABI，记录进程映射及 JNI 结果 |
| 设备与应用 | 部署、控制台或应用兼容性变化 | 分别记录冷启动、原 PID、交互、前台状态、退出原因和对照结果 |
| 性能和稳定性 | 宣称性能改善或候选发布 | 固定负载、设备、样本数和版本，报告耗时分布、资源峰值及异常 |

记录模板建议包含提交、主机架构、工具版本、镜像摘要、测试输入摘要、执行命令、预期和实际结果、通过及跳过数量、已知限制和恢复情况。脱敏摘要可附在 PR，原始证据保存在独立工作区。

真机差分、长期稳定性和自研引擎指标尚未自动化。后续计划见[路线图](../roadmap.md)。
