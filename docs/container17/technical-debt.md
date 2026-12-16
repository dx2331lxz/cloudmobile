# 临时方案退出条件

[任务树](milestones.md) · [实验依据](../../aosp/container17/README.md)

- 调试组件与 APEX 覆盖由 M1-12 固化构建和回退流程。
- 离线 netd、内存表和离线 DNS 诊断副本在 M2-01、02 以真实联网、权限和统计验收。
- [J32a](progress.md#nas-断网闹钟与应用联测) 的 UID 统计在缺表的隔离实例中返回不可用。M2-02 要覆盖真实内核表、零流量、非零流量与访问控制。内存统计只补充当前机器实际的 VMAP_STACK 位，不能据此认定内核配置与 VINTF 检查通过。
- [闹钟备用路径](../../aosp/container17/diagnostic/nas/README.md#j30-闹钟与应用查询)没有唤醒休眠设备的能力。仍需覆盖休眠导致的 elapsedRealtime 和 uptimeMillis 差值，以及待投递的非唤醒批次与较早唤醒批次共用 Handler 消息的情况。正式镜像应移除回调与锁屏读取探针。
- 在缺少 SELinux 的 NAS 上，[用户 0 目录适配](../../aosp/container17/diagnostic/nas/README.md#j40a-之后的用户目录准备)只能验证临时目录创建和传统文件权限。空白安装器挂载源也只解决用户 0 的路径缺失。M2-03、04 需以真实安装、加密卷、外部存储、OBB 目录和跨应用隔离复验。内存和渲染线程参数按当前规格选择，M3-03 需单独验证并发余量。
- [标签操作的复用评估](selinux-options.md)仍是 L4 讨论稿。全局 libselinux、libbinder 保持原版。J42a 在一次性空白卷实读用户 0 已解锁，未启用文件级加密。软件 KeyMint 不支持回滚保护，Android 自行重试成功。M2-04、M5-04 仍需核验持久化、再次解锁、拒绝路径和签名。
- NAS 的 minigbm 单平面 memfd 后端只验证软件显示。M3-01 记录宿主条件与恢复办法，M5-01 与 VKMS 路径跨机复核。
- lmkd 仅监控私有 system 子组，未覆盖整个实例。mlockall 和实时调度未成功。J40a 起的断网 PSI 配置不启动 BPF 内存事件监听，未覆盖真实内存事件。M3-03 单独验收内存压力和回收行为。
- 离线 APEX 仅支持已核验的空会话，软件 Gatekeeper 未验证凭据生命周期。M2-04 与 M5-04 单独验收。
- 离线 JAR 保留 netd 的全局流量告警拒绝，未收集局域网访问事件，M2-02 恢复真实监听并验证应用访问记录和隐私提示。ModuleStub 仅用于静音启动，M2-05 单独验证真实播放和录音。
- J17c 观察到 boot.art 读屏障不匹配和 132 条 restorecon 记录。J44a 在一次性卷将缓存进程上限调至 1，解锁后的缓存保护时长设为 0，出现系统主动回收空进程。实测峰值 506 个任务，距上限只有 6 个。J46a 进一步提前回收缓存进程，任务峰值 487，内存达到 1 GiB。仍需复测应用切换、冷启动开销、存储不足与内存压力。
- J17c 与 [J29a](progress.md#j29a-启动与回收复核) 的 `odsign.verification.success` 均为 0。init 已完成密钥启动阶段收尾，签名验证仍失败。M5-04 须单独核验[签名结果](../../aosp/container17/README.md#安全级别子对象与原版-odsign)。
