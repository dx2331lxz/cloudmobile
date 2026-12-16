# 启动与验收依赖

按[产品决策](../adr/0006-container17.md)整理验收依赖，服务可并发启动。

- M0 镜像 → 宿主预检与独立卷 → init、分区和 APEX → Binder、存储与基础服务。
- 服务路径涉及双 Zygote → SystemServer → 网络统计和策略 → ConnectivityService（依赖 DNS）→ AudioService → 配套设备及虚拟设备管理 → 生物识别（依赖 Gatekeeper）。详见 [NAS 启动顺序](../../aosp/container17/diagnostic/nas/README.md)。
- 显示路径涉及缓冲区、渲染、SurfaceFlinger 和合成器。可以独立验证已知像素。
- 两路汇合后分别核验开机属性、桌面、输入和重复启动。真实联网另在 M2 验收。

## 从 Gatekeeper 到桌面

以下依赖按[启动记录](progress.md#j26a-至-j29a-复盘)分开核验，阶段 600 返回后仍有并行任务可能终止原 SystemServer。

| 环节 | 依赖与观测 |
|---|---|
| 系统服务注册 | 软件 Gatekeeper 与 KeyMint 参与 keystore2 的共享密钥协商。J20b 中原 SystemServer 取得 gatekeeperd 提供的服务，随后发布 `lock_settings` |
| 用户 0 首次初始化 | LockSettingsService 经 keystore2 与软件 KeyMint 导入密钥，vold 接收保护请求。J29a 在无文件级加密的空白卷通过。J40a 进入后续首次密钥操作，仍需用户目录准备成功 |
| 备用闹钟 | NAS 上唤醒定时器不可用，Handler 取出到期批次后要区分监听器和 PendingIntent，再设置下一批。以原进程内接收端实收为准，见[联测](progress.md#nas-断网闹钟与应用联测) |
| 应用启动 | Zygote 需要应用私有挂载和进程组。SystemUI 读取锁屏类型还需查询 `lock_settings`，服务注册、应用查询、成功读取与窗口显示分别核验 |
| 资源与统计 | 容器配额与运行时看到的宿主 CPU、内核配置及 BPF 目录不同。分别核验 ART 堆上限、总线程数、内存统计和离线流量统计。Java 报内存不足时需对照 cgroup 的内存事件与任务数限额事件 |
| 开机与用户状态 | r2 的 ActivityManagerService 先写开机属性，再通知 UserController。J37b 的开机属性为 1，用户 0 仍处于 RUNNING_LOCKED。J42a 经过首次密钥操作、vold 目录准备和状态转换，实读 RUNNING_UNLOCKED。单独核验 APEX 通知与原进程 |
| 桌面与输入 | 首个 HOME 是 Provision。解锁后 Settings 的 FallbackHome 要解析到其他 HOME 才退出。Launcher3 可因 Quickstep 提前启动。小部件功能声明影响服务发布，搜索框需要角色和搜索服务。须核实窗口焦点、前台 Activity 和进程身份，再按 [M1-07 至 11](milestones.md#m1-首次可交互离线桌面)验证完整开机与交互 |
