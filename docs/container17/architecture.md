# 启动与验收依赖

按[产品决策](../adr/0006-container17.md)整理验收依赖，服务可并发启动。

- M0 镜像 → 宿主预检与独立卷 → init、分区和 APEX → Binder、存储与基础服务。
- 服务路径涉及双 Zygote → SystemServer → 网络统计和策略 → ConnectivityService（依赖 DNS）→ AudioService → 配套设备及虚拟设备管理 → 生物识别（依赖 Gatekeeper）→ Framework 就绪。详见 [NAS 启动顺序](../../aosp/container17/diagnostic/nas/README.md)。
- 显示路径涉及缓冲区、渲染、SurfaceFlinger 和合成器。可以独立验证已知像素。
- 两路汇合后分别核验开机属性、桌面、输入和重复启动。真实联网另在 M2 验收。
